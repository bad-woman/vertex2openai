"""
流式工具调用参数分片聚合器（支持 streamFunctionCallArguments / partialArgs / willContinue
与合成传输工具实时流式直通拆包）。

从原 message_processing.py 精准拆离，message_processing.py 保留同名兼容导出以确保所有既有调用方零破坏。
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from synthetic_wrapper import (
    SyntheticTailGuard,
    extract_raw_synthetic_text,
    is_content_json_path,
    is_done_json_path,
    prefill_appears_repeated,
)


# ============================================================
# 流式工具调用参数分片聚合器（支持 streamFunctionCallArguments / partialArgs / willContinue）
# ============================================================

_JSON_PATH_TOKEN_RE = re.compile(r"\.([A-Za-z0-9_$-]+)|\[(\d+)\]|\[['\"]([^'\"]+)['\"]\]")


def _parse_json_path_tokens(json_path: str) -> List[Any]:
    """将 RFC 9535 JSONPath（如 $.tables[0].name 或 $['a.b'][1]）解析为路径键列表。"""
    s = (json_path or "").strip()
    if s.startswith("$"):
        s = s[1:]
    if not s:
        return []
    tokens: List[Any] = []
    for m in _JSON_PATH_TOKEN_RE.finditer(s):
        if m.group(1) is not None:
            tokens.append(m.group(1))
        elif m.group(2) is not None:
            tokens.append(int(m.group(2)))
        elif m.group(3) is not None:
            tokens.append(m.group(3))
    if not tokens and s.startswith("."):
        tokens = [seg for seg in s.split(".") if seg]
    return tokens


def _extract_partial_arg_value(parg: Any) -> Tuple[bool, Any, bool]:
    """从单个 PartialArg（SDK 对象或字典）提取 (是否有值, 值, will_continue)。"""
    def _get(k_snake: str, k_camel: str):
        if isinstance(parg, dict):
            return parg.get(k_camel, parg.get(k_snake))
        return getattr(parg, k_snake, getattr(parg, k_camel, None))

    wc = bool(_get("will_continue", "willContinue"))

    sv = _get("string_value", "stringValue")
    if sv is not None:
        return True, str(sv), wc

    nv = _get("number_value", "numberValue")
    if nv is not None:
        if isinstance(nv, float) and nv.is_integer():
            return True, int(nv), wc
        return True, nv, wc

    bv = _get("bool_value", "boolValue")
    if bv is not None:
        return True, bool(bv), wc

    if isinstance(parg, dict) and ("nullValue" in parg or "null_value" in parg):
        return True, None, wc
    if not isinstance(parg, dict) and getattr(parg, "null_value", None) is not None:
        return True, None, wc

    return False, None, wc


def _json_path_exists(root: Any, tokens: List[Any]) -> bool:
    """检查 RFC 9535 JSONPath 对应的叶子键是否已在当前 args 字典中存在（用于识别同名并行工具调用边界）。"""
    if not tokens:
        return False
    curr: Any = root
    for key in tokens:
        if isinstance(key, int):
            if not isinstance(curr, list) or key < 0 or key >= len(curr) or curr[key] is None:
                return False
            curr = curr[key]
        else:
            if not isinstance(curr, dict) or key not in curr:
                return False
            curr = curr[key]
    return True


def _set_json_path_value(root: Dict[str, Any], tokens: List[Any], value: Any, append_string: bool = False) -> None:
    """在嵌套字典/列表中按路径写入或追加（用于流式字符串分片）值。"""
    if not tokens:
        return
    curr: Any = root
    for idx in range(len(tokens) - 1):
        key = tokens[idx]
        next_key = tokens[idx + 1]
        want_list = isinstance(next_key, int)
        if isinstance(key, int):
            if not isinstance(curr, list):
                return
            while len(curr) <= key:
                curr.append([] if want_list else {})
            if curr[key] is None or not isinstance(curr[key], (list if want_list else dict)):
                curr[key] = [] if want_list else {}
            curr = curr[key]
        else:
            if not isinstance(curr, dict):
                return
            if key not in curr or not isinstance(curr[key], (list if want_list else dict)):
                curr[key] = [] if want_list else {}
            curr = curr[key]

    last_key = tokens[-1]
    if isinstance(last_key, int):
        if not isinstance(curr, list):
            return
        while len(curr) <= last_key:
            curr.append(None)
        if append_string and isinstance(curr[last_key], str) and isinstance(value, str):
            curr[last_key] = curr[last_key] + value
        else:
            curr[last_key] = value
    else:
        if not isinstance(curr, dict):
            return
        if append_string and isinstance(curr.get(last_key), str) and isinstance(value, str):
            curr[last_key] = curr[last_key] + value
        else:
            curr[last_key] = value


class FunctionCallStreamAssembler:
    """将 Gemini streamFunctionCallArguments 的分片 FunctionCall (partialArgs / willContinue)
    安全聚合成完整的函数调用事件，同时支持合成传输工具 (compose_reply) 的实时流式直通拆包、
    融合低误杀尾部保护（SyntheticTailGuard）与二次重复调用前缀抑制。"""

    _SAME_DRAFT_PROBE = 40
    _MAX_FULL_TRACK = 200_000

    def __init__(self, synthetic_tool_name: str = "", prefill_text: str = ""):
        self._pending: Optional[Dict[str, Any]] = None
        self.synthetic_tool_name: str = (synthetic_tool_name or "").strip()
        self.prefill_text: str = prefill_text or ""
        self.synthetic_hit: bool = False
        self.synthetic_halted: bool = False
        self.synthetic_halt_reason: str = ""
        self._synth_eof_sealed: bool = False
        self._pending_is_synthetic: bool = False
        self._saw_synth_partial: bool = False
        self._last_synth_path: str = ""
        self._synth_signature: Optional[bytes] = None
        self._turn_signature: Optional[bytes] = None
        self._real_calls_emitted: int = 0
        self._synth_total_received: int = 0
        self._cur_synth_call_head: str = ""
        self._cur_synth_call_len: int = 0
        self._last_synth_call_head: str = ""
        self._last_synth_call_len: int = 0
        self._full_emitted: str = ""
        self._head_sample: str = ""
        self._prefill_checked: bool = not bool(self.prefill_text)
        self._tail_guard: SyntheticTailGuard = SyntheticTailGuard(tool_name=self.synthetic_tool_name)
        # 第二次重复调用探测状态（流式下先扣住前 40 字确认是否从头复述第一遍正文）
        self._dup_probe: Optional[str] = None
        self._dup_probe_base: str = ""
        self._dup_base: Optional[str] = None
        self._dup_acc: str = ""
        self._dup_sent: int = 0

    def note_turn_signature(self, sig: Optional[bytes]) -> None:
        """记录本轮候选在普通文本/思考 Part 或收尾块上收到的真实思考签名，供同轮无独立签名的首个工具调用自动继承。"""
        if sig:
            self._turn_signature = sig

    def _attach_fallback_synth_sig(self, calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """当同轮前面 Part 或合成工具携带了真实思考签名，而首个真实工具自身无签名时，自动将真签名继承给首个真实工具。"""
        for item in calls:
            if item.get("thought_signature"):
                self._turn_signature = item["thought_signature"]
            elif self._real_calls_emitted == 0 and self._turn_signature:
                item["thought_signature"] = self._turn_signature
            self._real_calls_emitted += 1
        return calls

    def _ensure_guard_seeded(self, force: bool = False) -> None:
        if self._prefill_checked:
            return
        probe_target = min(len(self.prefill_text.lstrip(" \t\r\n")), 24)
        cur_non_ws = len(self._head_sample.lstrip(" \t\r\n"))
        if not force and cur_non_ws < max(4, probe_target):
            return
        self._prefill_checked = True
        if not prefill_appears_repeated(self.prefill_text, self._head_sample):
            self._tail_guard.seed_prefill(self.prefill_text)

    def _record_emitted(self, text: str) -> str:
        if text and len(self._full_emitted) < self._MAX_FULL_TRACK:
            self._full_emitted += text[: self._MAX_FULL_TRACK - len(self._full_emitted)]
        return text

    def _filter_duplicate_call(self, delta: str, final: bool = False) -> Tuple[str, bool]:
        """处理同轮第二次 compose_reply 调用的重复前缀抑制与差值续接。返回 (放行增量, 是否应立即收口熔断)。"""
        if self._dup_probe is not None:
            self._dup_probe += delta or ""
            if len(self._dup_probe.strip()) < self._SAME_DRAFT_PROBE and not final:
                return "", False
            probe, self._dup_probe = self._dup_probe, None
            p_strip = probe.strip()
            head = min(self._SAME_DRAFT_PROBE, len(p_strip))
            if head >= 20 and self._dup_probe_base[:head] == p_strip[:head]:
                print("⚠️ [抗截断保护] 检测到模型重复发起 compose_reply 复述正文，已自动抑制重复前缀。")
                self._dup_base = self._dup_probe_base
                self._dup_acc = ""
                self._dup_sent = 0
                delta = probe
            else:
                delta = probe

        if self._dup_base is not None:
            self._dup_acc += delta or ""
            acc = self._dup_acc.lstrip()
            base = self._dup_base
            if len(acc) <= len(base):
                if base.startswith(acc.rstrip()) or base.startswith(acc):
                    return "", False
                return "", True
            if acc.startswith(base):
                extra = acc[len(base) :]
                out_extra = extra[self._dup_sent :]
                self._dup_sent = len(extra)
                return out_extra, False
            return "", True

        return delta, False

    def has_pending(self) -> bool:
        return self._pending is not None

    def has_received_synthetic_text(self) -> bool:
        return self._synth_total_received > 0 or bool(self._tail_guard._held)

    def has_unclosed_synthetic(self) -> bool:
        return bool(self._pending_is_synthetic)

    def pop_synth_signature(self) -> Optional[bytes]:
        """取出尚未随增量发出的合成工具思考签名（用于短回复在 flush_synthetic_tail 收尾时无损补挂签名）。"""
        sig = self._synth_signature
        self._synth_signature = None
        return sig

    def flush_synthetic_tail(self) -> str:
        """冲刷合成工具滑动尾窗中剩余的文本（流结束时调用，执行 EOF 级孤立闭合残片与收尾念叨修剪）。"""
        self._saw_synth_partial = False
        self._pending_is_synthetic = False
        self._last_synth_path = ""
        if self.synthetic_halted:
            return ""
        extra_out = ""
        if self._dup_probe is not None or self._dup_base is not None:
            rem_d, dup_stop = self._filter_duplicate_call("", final=True)
            if rem_d:
                self._ensure_guard_seeded(force=True)
                extra_out += self._tail_guard.feed(rem_d)
            if dup_stop and not self._tail_guard.halted:
                self.synthetic_halted = True
                self.synthetic_halt_reason = "模型重复发起 compose_reply 并复述正文"
        if self._tail_guard.halted:
            self.synthetic_halted = True
            self.synthetic_halt_reason = self._tail_guard.reason or "闭合溢出"
            return self._record_emitted(extra_out)
        self._ensure_guard_seeded(force=True)
        flushed = self._tail_guard.flush(self._full_emitted + extra_out)
        if self._tail_guard.chatter_trimmed and not self.synthetic_halted:
            self.synthetic_halted = True
            self.synthetic_halt_reason = self._tail_guard.reason or "收尾念叨切除"
        return self._record_emitted(extra_out + flushed)

    def feed_with_synthetic(
        self, fc: Any, thought_signature: Optional[bytes] = None
    ) -> Tuple[List[Dict[str, Any]], str, Optional[bytes]]:
        """喂入一个 function_call 对象或字典。
        返回: (已聚合完成的真实工具调用列表, 合成工具实时提取出的正文增量文本, 合成工具携带的思考签名)
        """
        if fc is None:
            return [], "", None

        if isinstance(fc, dict):
            fc_id = str(fc.get("id") or "").strip() or None
            fc_name = str(fc.get("name") or "").strip()
            fc_args = fc.get("args")
            fc_partial = fc.get("partialArgs") if "partialArgs" in fc else fc.get("partial_args")
            fc_will_continue = bool(fc.get("willContinue") if "willContinue" in fc else fc.get("will_continue"))
        else:
            fc_id = str(getattr(fc, "id", "") or "").strip() or None
            fc_name = str(getattr(fc, "name", "") or "").strip()
            fc_args = getattr(fc, "args", None)
            fc_partial = getattr(fc, "partial_args", None)
            fc_will_continue = bool(getattr(fc, "will_continue", False))

        is_synth = False
        if self.synthetic_tool_name:
            if fc_name == self.synthetic_tool_name:
                is_synth = True
            elif not fc_name and (self._pending_is_synthetic or self._synth_eof_sealed or self.synthetic_halted):
                is_synth = True

        if is_synth:
            has_args = isinstance(fc_args, dict) and len(fc_args) > 0
            has_partial = isinstance(fc_partial, list) and len(fc_partial) > 0

            if self.synthetic_halted:
                if thought_signature:
                    self._synth_signature = thought_signature
                    self._turn_signature = thought_signature
                self._pending_is_synthetic = bool(fc_will_continue)
                return [], "", None

            if self._synth_eof_sealed:
                # 若同轮显式发起了一次全新的 compose_reply 调用（而非上一次调用的无名/空收尾残片），解除封口并启用重复探测
                if fc_name == self.synthetic_tool_name and (has_args or has_partial or fc_will_continue):
                    self._synth_eof_sealed = False
                    self._saw_synth_partial = False
                    self._last_synth_path = ""
                    self._cur_synth_call_head = ""
                    self._cur_synth_call_len = 0
                    base_prev = self._full_emitted.strip()
                    if len(base_prev) >= self._SAME_DRAFT_PROBE and self._dup_probe is None and self._dup_base is None:
                        self._dup_probe = ""
                        self._dup_probe_base = base_prev
                else:
                    if thought_signature:
                        self._synth_signature = thought_signature
                        self._turn_signature = thought_signature
                    self._pending_is_synthetic = bool(fc_will_continue)
                    return [], "", None

            ready_real: List[Dict[str, Any]] = []
            if self._pending is not None:
                ready_real.append(self._finalize_pending())

            self.synthetic_hit = True
            self._pending_is_synthetic = bool(fc_will_continue)
            if thought_signature:
                self._synth_signature = thought_signature
                self._turn_signature = thought_signature
            if ready_real:
                self._attach_fallback_synth_sig(ready_real)

            synth_deltas: List[str] = []
            saw_done_signal = False
            any_parg_wc = False

            if has_partial:
                for parg in fc_partial:
                    raw_path = (
                        parg.get("jsonPath", parg.get("json_path"))
                        if isinstance(parg, dict)
                        else getattr(parg, "json_path", getattr(parg, "jsonPath", None))
                    )
                    path_str = str(raw_path or "").strip() or self._last_synth_path
                    if path_str:
                        self._last_synth_path = path_str
                    tokens = _parse_json_path_tokens(path_str)
                    if is_done_json_path(tokens, path_str):
                        has_done_val, done_val, p_wc = _extract_partial_arg_value(parg)
                        if p_wc:
                            any_parg_wc = True
                        if not has_done_val or done_val is not False:
                            saw_done_signal = True
                        continue
                    has_val, val, p_wc = _extract_partial_arg_value(parg)
                    if p_wc:
                        any_parg_wc = True
                    if has_val and isinstance(val, str) and val:
                        if is_content_json_path(tokens, path_str) or not tokens:
                            synth_deltas.append(val)
                            self._saw_synth_partial = True
            elif has_args and not self._saw_synth_partial:
                raw_extracted = extract_raw_synthetic_text(fc_args, emit_tool_name=self.synthetic_tool_name)
                if raw_extracted:
                    is_dup_full = bool(
                        self._last_synth_call_head
                        and (
                            (len(raw_extracted) == self._last_synth_call_len and raw_extracted[:120] == self._last_synth_call_head)
                            or (len(self._last_synth_call_head) >= 80 and raw_extracted.startswith(self._last_synth_call_head))
                        )
                    )
                    if not is_dup_full:
                        synth_deltas.append(raw_extracted)

            eff_will_continue = bool(fc_will_continue or any_parg_wc)
            self._pending_is_synthetic = bool(eff_will_continue or (has_partial and not saw_done_signal))

            incoming_text = "".join(synth_deltas)
            if incoming_text:
                self._synth_total_received += len(incoming_text)
                self._cur_synth_call_len += len(incoming_text)
                if len(self._cur_synth_call_head) < 120:
                    need_h = 120 - len(self._cur_synth_call_head)
                    self._cur_synth_call_head += incoming_text[:need_h]
                if len(self._head_sample) < 64:
                    self._head_sample += incoming_text[: 64 - len(self._head_sample)]

            should_seal = bool(
                saw_done_signal
                or (not has_partial and not eff_will_continue)
            )

            filtered_text, dup_stop = self._filter_duplicate_call(incoming_text, final=should_seal)
            self._ensure_guard_seeded(force=(should_seal or dup_stop or len(self._head_sample) >= 24))

            out_text = ""
            if filtered_text:
                out_text = self._tail_guard.feed(filtered_text)

            if self._tail_guard.halted or dup_stop:
                if dup_stop and not self._tail_guard.halted:
                    out_text += self._tail_guard.flush(self._full_emitted + out_text)
                    self.synthetic_halt_reason = "模型重复发起 compose_reply 并复述正文"
                else:
                    self.synthetic_halt_reason = self._tail_guard.reason or "闭合溢出"
                self.synthetic_halted = True
                self._pending_is_synthetic = False
                self._saw_synth_partial = False
                self._last_synth_path = ""
                self._synth_eof_sealed = True
                sig_to_emit = self._synth_signature
                self._synth_signature = None
                return ready_real, self._record_emitted(out_text), sig_to_emit

            if should_seal:
                # 仅在收到 $.done=true、非分片整包结束或显式空收尾帧时才进入收口并冲刷尾窗；
                # 若分片流中某个 $.content 块漏带 will_continue 且尚未收到收尾帧，绝不提前按 EOF 裁剪或封口丢弃后续正文！
                self._last_synth_path = ""
                if not eff_will_continue:
                    self._saw_synth_partial = False
                    if self._cur_synth_call_head:
                        self._last_synth_call_head = self._cur_synth_call_head
                        self._last_synth_call_len = self._cur_synth_call_len
                        self._cur_synth_call_head = ""
                        self._cur_synth_call_len = 0
                flushed = self._tail_guard.flush(self._full_emitted + out_text)
                out_text += flushed
                if self._tail_guard.chatter_trimmed:
                    self.synthetic_halted = True
                    self.synthetic_halt_reason = self._tail_guard.reason or "收尾念叨切除"
                if (not eff_will_continue) or self._tail_guard.trimmed_at_eof or self._tail_guard.halted:
                    self._synth_eof_sealed = True
                sig_to_emit = self._synth_signature
                self._synth_signature = None
                return ready_real, self._record_emitted(out_text), sig_to_emit

            sig_to_emit = None
            if out_text:
                sig_to_emit = self._synth_signature
                self._synth_signature = None
            return ready_real, self._record_emitted(out_text), sig_to_emit

        # 若此前处于合成工具分片但本块切换到了真实工具名，先冲刷合成尾窗再处理真实工具调用
        flushed_synth = ""
        flushed_sig: Optional[bytes] = None
        if fc_name and self.synthetic_tool_name and fc_name != self.synthetic_tool_name:
            if self._tail_guard._held or self._dup_probe is not None:
                flushed_synth = self.flush_synthetic_tail()
                flushed_sig = self.pop_synth_signature()
            self._pending_is_synthetic = False
            self._last_synth_path = ""

        return self._attach_fallback_synth_sig(self.feed(fc, thought_signature=thought_signature)), flushed_synth, flushed_sig

    def feed(self, fc: Any, thought_signature: Optional[bytes] = None) -> List[Dict[str, Any]]:
        """喂入一个真实 function_call 对象或字典，返回目前已聚合完成的调用列表。"""
        if fc is None:
            return []

        if isinstance(fc, dict):
            fc_id = str(fc.get("id") or "").strip() or None
            fc_name = str(fc.get("name") or "").strip()
            fc_args = fc.get("args")
            fc_partial = fc.get("partialArgs") if "partialArgs" in fc else fc.get("partial_args")
            fc_will_continue = bool(fc.get("willContinue") if "willContinue" in fc else fc.get("will_continue"))
        else:
            fc_id = str(getattr(fc, "id", "") or "").strip() or None
            fc_name = str(getattr(fc, "name", "") or "").strip()
            fc_args = getattr(fc, "args", None)
            fc_partial = getattr(fc, "partial_args", None)
            fc_will_continue = bool(getattr(fc, "will_continue", False))

        if thought_signature:
            self._turn_signature = thought_signature

        has_args = isinstance(fc_args, dict) and len(fc_args) > 0
        has_partial = isinstance(fc_partial, list) and len(fc_partial) > 0

        if not fc_name and not has_args and not has_partial and not fc_will_continue and self._pending is None:
            return []

        ready: List[Dict[str, Any]] = []

        same_id = bool(fc_id and self._pending and self._pending.get("id") and fc_id == self._pending.get("id"))
        starts_new_same_name_call = False
        if self._pending is not None and fc_name and not same_id:
            if not has_partial and has_args:
                # 完整非分片 args 到达时，必为一次新调用
                starts_new_same_name_call = True
            elif not has_partial and not has_args and fc_will_continue and self._pending.get("has_payload"):
                # 前一调用已有参数负载，此时又收到带 name + willContinue=True 的起始帧，说明进入下一次并行同名调用
                starts_new_same_name_call = True
            elif has_partial and self._pending.get("has_payload") and not self._pending.get("string_continuing"):
                first_parg = fc_partial[0]
                first_raw_path = (
                    first_parg.get("jsonPath", first_parg.get("json_path"))
                    if isinstance(first_parg, dict)
                    else getattr(first_parg, "json_path", getattr(first_parg, "jsonPath", None))
                )
                first_tokens = _parse_json_path_tokens(str(first_raw_path or "").strip())
                if first_tokens and _json_path_exists(self._pending.get("args"), first_tokens):
                    starts_new_same_name_call = True

        if self._pending is not None and (
            (fc_name and self._pending["name"] and fc_name != self._pending["name"])
            or (fc_id and self._pending.get("id") and fc_id != self._pending["id"])
            or starts_new_same_name_call
        ):
            ready.append(self._finalize_pending())

        if self._pending is None and fc_name and not has_partial and not fc_will_continue:
            ready.append({
                "id": fc_id,
                "name": fc_name,
                "args": dict(fc_args) if isinstance(fc_args, dict) else {},
                "thought_signature": thought_signature,
            })
            return ready

        if self._pending is None:
            self._pending = {
                "id": fc_id,
                "name": fc_name or "unknown",
                "args": dict(fc_args) if isinstance(fc_args, dict) else {},
                "thought_signature": thought_signature,
                "last_path": "",
                "string_continuing": False,
                "has_payload": bool(has_args or has_partial),
            }
        else:
            if fc_id and not self._pending.get("id"):
                self._pending["id"] = fc_id
            if fc_name and (not self._pending.get("name") or self._pending["name"] == "unknown"):
                self._pending["name"] = fc_name
            if thought_signature and not self._pending.get("thought_signature"):
                self._pending["thought_signature"] = thought_signature
            if has_args and not has_partial:
                self._pending["args"].update(fc_args)
                self._pending["has_payload"] = True
            if has_partial:
                self._pending["has_payload"] = True

        if has_partial:
            for parg in fc_partial:
                raw_path = (
                    parg.get("jsonPath", parg.get("json_path"))
                    if isinstance(parg, dict)
                    else getattr(parg, "json_path", getattr(parg, "jsonPath", None))
                )
                path_str = str(raw_path or "").strip() or self._pending["last_path"]
                has_val, val, arg_wc = _extract_partial_arg_value(parg)
                if has_val and path_str:
                    tokens = _parse_json_path_tokens(path_str)
                    append_str = bool(
                        isinstance(val, str)
                        and self._pending["string_continuing"]
                        and path_str == self._pending["last_path"]
                    )
                    _set_json_path_value(self._pending["args"], tokens, val, append_string=append_str)
                    self._pending["last_path"] = path_str
                    self._pending["string_continuing"] = bool(arg_wc and isinstance(val, str))
                elif not arg_wc:
                    self._pending["string_continuing"] = False

        if not fc_will_continue:
            ready.append(self._finalize_pending())

        return ready

    def flush(self) -> List[Dict[str, Any]]:
        """流结束时冲刷尚未收到 willContinue=False 尾块的残留函数调用。"""
        if self._pending is None:
            return []
        return self._attach_fallback_synth_sig([self._finalize_pending()])

    def _finalize_pending(self) -> Dict[str, Any]:
        item = self._pending
        self._pending = None
        return {
            "id": item.get("id"),
            "name": item.get("name") or "unknown",
            "args": item.get("args") or {},
            "thought_signature": item.get("thought_signature"),
        }
