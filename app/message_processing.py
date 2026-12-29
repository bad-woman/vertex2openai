import base64
import re
import json
import time
import uuid
import httpx
from typing import List, Dict, Any, Optional, Tuple
import config as app_config
import model_capabilities as mc
from runtime_state import app_state
from signature_store import (
    signature_store,
    image_signature_store,
    image_lead_text_signature_store,
    text_signature_store,
    SKIP_VALIDATOR_SENTINEL,
    SignatureRecord,
    SignatureState,
)
from synthetic_wrapper import (
    extract_synthetic_content,
    make_bad_woman_response_id,
)

from google.genai import types
from models import OpenAIMessage, normalize_content_part

from media_utils import (
    Image,
    MAX_REMOTE_IMAGE_BYTES,
    MAX_REMOTE_IMAGE_REDIRECTS,
    _MIME_BY_EXT,
    _AUDIO_MIME_BY_FORMAT,
    optimize_image_bytes,
    strip_gateway_safety_ratings_html,
    _split_markdown_text_and_images_to_parts,
    _extract_markdown_images_to_parts,
    _infer_mime_type,
    _decode_data_uri_or_b64,
    _is_youtube_url,
    _is_blocked_host,
    fetch_remote_media,
    fetch_remote_image,
    _extract_openai_media_part,
    _wire_image_part,
    openai_content_to_wire_parts,
)
from prefill_compat import (
    _message_text,
    _is_empty_message,
    DEFAULT_PREFILL_INSTRUCTION,
    DEFAULT_KEEP_TURN_NUDGE,
    DEFAULT_IMAGE_PREFILL_NUDGE,
    select_prefill_template,
    format_prefill_compat_log,
    apply_console_injection,
    _VOID_HTML_TAGS,
    _ANY_TAG_TOKEN_RE,
    _HTML_COMMENT_RE,
    _COT_EXACT_NAMES,
    _COT_SUBSTR_HINTS,
    _NON_COT_BODY_OR_LAYOUT_HINTS,
    _STANDARD_HTML_LAYOUT_TAGS,
    _mask_code_and_comments,
    _scan_unclosed_tag_stack,
    _is_cot_semantic_tag,
    detect_unclosed_tag,
    detect_unclosed_cot_tag,
    build_cot_guard,
    _append_control_to_last_user,
    apply_prefill_compat,
    strip_prefill_overlap,
    PrefillDeduper,
)
from fc_stream_assembler import (
    _JSON_PATH_TOKEN_RE,
    _parse_json_path_tokens,
    _extract_partial_arg_value,
    _json_path_exists,
    _set_json_path_value,
    FunctionCallStreamAssembler,
)


SUPPORTED_ROLES = ["user", "model", "function"]

LEGACY_THOUGHT_SEP = "__thought__"


def _signature_bytes(part: Any, fc: Any = None) -> Optional[bytes]:
    """从 part / function_call 上取出思考签名，统一成 bytes。"""
    sig = None
    if isinstance(part, dict):
        sig = part.get("thoughtSignature") or part.get("thought_signature")
    elif part is not None:
        sig = getattr(part, "thought_signature", None)

    if sig is None:
        if isinstance(fc, dict):
            sig = fc.get("thoughtSignature") or fc.get("thought_signature")
        elif fc is not None:
            sig = getattr(fc, "thought_signature", None)

    if isinstance(sig, bytes):
        return sig or None
    if isinstance(sig, str) and sig:
        try:
            return base64.b64decode(sig)
        except Exception:
            return sig.encode("utf-8")
    return None


def encode_thought_signature(signature: Optional[bytes]) -> Optional[str]:
    """Encode SDK signature bytes for the documented OpenAI extension."""
    if not signature:
        return None
    return base64.b64encode(signature).decode("ascii")


def thought_signature_extra(signature: Optional[bytes], part_kind: Optional[str] = None) -> Optional[dict]:
    encoded = encode_thought_signature(signature)
    if not encoded:
        return None
    google = {"thought_signature": encoded}
    if part_kind:
        google["thought_signature_part"] = part_kind
    return {"google": google}


def _extra_google(value: Any) -> dict:
    extra = value.get("extra_content") if isinstance(value, dict) else getattr(value, "extra_content", None)
    return (extra.get("google") or {}) if isinstance(extra, dict) and isinstance(extra.get("google"), dict) else {}


def signature_from_extra(value: Any) -> Tuple[Optional[bytes], Optional[str]]:
    google = _extra_google(value)
    encoded = google.get("thought_signature")
    if not encoded:
        return None, google.get("thought_signature_part")
    if isinstance(encoded, bytes):
        return encoded, google.get("thought_signature_part")
    try:
        return base64.b64decode(str(encoded), validate=True), google.get("thought_signature_part")
    except Exception:
        return str(encoded).encode("utf-8"), google.get("thought_signature_part")


def ordinary_part_metadata(kind: str, text: str, signature: Optional[bytes]) -> dict:
    item = {"kind": kind, "text": text}
    encoded = encode_thought_signature(signature)
    if encoded:
        item["thought_signature"] = encoded
    return item


def ordinary_parts_from_extra(value: Any) -> Optional[List[types.Part]]:
    """Restore exact flattened ordinary Part boundaries from bridge metadata."""
    raw = _extra_google(value).get("ordinary_parts")
    if not isinstance(raw, list):
        return None
    parts: List[types.Part] = []
    for item in raw:
        if not isinstance(item, dict):
            return None
        kind = item.get("kind")
        text = item.get("text")
        if kind not in {"text", "thought", "signature_only"} or not isinstance(text, str):
            return None
        if kind == "text" and "data:image/" in text:
            return None
        encoded = item.get("thought_signature")
        signature = None
        if encoded:
            try:
                signature = base64.b64decode(str(encoded), validate=True)
            except Exception:
                signature = str(encoded).encode("utf-8")
        parts.append(types.Part(
            text=text,
            thought=(True if kind == "thought" else None),
            thought_signature=signature,
        ))
    return parts


def build_tool_call_id(fc: Any, part: Any,
                       missing_state: SignatureState = SignatureState.UNKNOWN) -> str:
    """Return a short OpenAI call id and cache signed/unsigned topology fallback."""
    raw_id = getattr(fc, "id", None) or ""
    if not isinstance(raw_id, str):
        raw_id = str(raw_id)
    has_upstream_id = bool(raw_id.strip())
    real_id = raw_id.strip() if has_upstream_id else ("call_" + uuid.uuid4().hex[:16])

    sig = _signature_bytes(part, fc)
    if sig:
        signature_store.put_record(
            real_id, SignatureRecord(SignatureState.SIGNED, sig, upstream_id=has_upstream_id)
        )
    elif missing_state is SignatureState.UNSIGNED_FOLLOWER:
        signature_store.put_unsigned_follower(real_id, upstream_id=has_upstream_id)
    elif missing_state is SignatureState.NO_THOUGHT:
        signature_store.put_no_thought(real_id, upstream_id=has_upstream_id)
    else:
        signature_store.put_unknown(real_id, upstream_id=has_upstream_id)
    return real_id


def _should_emit_tool_id(tool_call_id: str) -> bool:
    """仅当 ID 为上游签发（任意前缀，通过缓存识别）或官方 function-call- 前缀时透传给 Vertex AI，
    确保 FunctionCall 与 FunctionResponse 严格对称，且不向下游未发 ID 的旧轮次注入本地伪造 ID。"""
    if not tool_call_id:
        return False
    return tool_call_id.startswith("function-call-") or signature_store.is_upstream_id(tool_call_id)


def resolve_tool_call_signature(tool_call_id: str,
                                require_signature: bool = False,
                                explicit_signature: Optional[bytes] = None,
                                explicit_unsigned: bool = False,
                                fallback_counter: Optional[List[int]] = None) -> Tuple[str, Optional[bytes]]:
    """Restore (real id, signature) with explicit OpenAI metadata first."""
    real_id = tool_call_id or ""
    sig: Optional[bytes] = explicit_signature

    if LEGACY_THOUGHT_SEP in real_id:
        real_id, _, encoded = real_id.partition(LEGACY_THOUGHT_SEP)
        if sig is None:
            try:
                sig = base64.b64decode(encoded) or None
            except Exception:
                sig = None

    record = signature_store.get_record(real_id) if sig is None and not explicit_unsigned else None
    if sig is None and record and record.state is SignatureState.SIGNED:
        sig = record.signature
    is_unsigned_follower = explicit_unsigned or bool(
        record and record.state is SignatureState.UNSIGNED_FOLLOWER)
    is_native_no_thought = bool(record and record.state is SignatureState.NO_THOUGHT)

    if sig is None and require_signature and not is_unsigned_follower:
        sig = SKIP_VALIDATOR_SENTINEL
        if not is_native_no_thought:
            if fallback_counter is not None:
                fallback_counter[0] += 1
            else:
                print("⚠️ [工具调用] 历史工具调用未携带思考签名，已自动补全官方跳过校验哨兵。")

    return real_id, sig


def _requires_signature(model_name: str) -> bool:
    """该模型是否强校验思考签名（Gemini 3.x / 4.x 家族及生图模型）。"""
    if not model_name:
        return False
    try:
        prof = mc.get_profile(model_name)
        if prof.get("is_image"):
            return True
        return prof.get("family") in ("g3", "g4")
    except Exception:
        return False


def _is_image_signature_model(model_name: str) -> bool:
    """判断是否为强校验生图模型（如 Nano Banana / Gemini 3+ Image），与普通文字模型彻底隔离。"""
    if not model_name:
        return False
    try:
        prof = mc.get_profile(model_name)
        return bool(prof.get("is_image") and prof.get("thinking_kind") is not None)
    except Exception:
        return False


def _set_part_thought_signature(part: Any, sig: bytes) -> Any:
    try:
        return part.model_copy(update={"thought_signature": sig})
    except Exception:
        try:
            setattr(part, "thought_signature", sig)
        except Exception:
            pass
        return part


def _ensure_image_model_turn_signatures(parts: List[Any], model_name: str) -> List[Any]:
    """生图模型多轮对话历史 model 轮次出站终检（仅对强校验生图模型调用，不影响任何文字模型）：
    对照 Google 官方 Image Generation Thought Signatures 规范：
    1. 清除夹杂在图片旁、无签名的纯空白文本 Part（防止客户端空文本块占位 part position 1 触发 400）；
    2. 非思考图片 Part（inline_data / file_data）缺签名 → 查 image_signature_store，未命中补官方免校验哨兵；
    3. 首个非思考 Part 若为 text 且缺签名 → 优先按 (model, 首图, 文本) 查 image_lead_text_signature_store，
       次查纯文本索引，均未命中则补官方免校验哨兵（skip_thought_signature_validator）；
    4. 图片之后的跟随文本 Part 不强制加签（严格遵循官方规则）。
    """
    if not parts:
        return parts

    has_media = any(
        (getattr(p, "inline_data", None) is not None or getattr(p, "file_data", None) is not None)
        and getattr(p, "thought", None) is not True
        for p in parts
    )
    if has_media:
        cleaned: List[Any] = []
        for p in parts:
            is_blank_text = (
                getattr(p, "thought", None) is not True
                and getattr(p, "function_call", None) is None
                and getattr(p, "function_response", None) is None
                and getattr(p, "inline_data", None) is None
                and getattr(p, "file_data", None) is None
                and getattr(p, "thought_signature", None) is None
                and isinstance(getattr(p, "text", None), str)
                and not getattr(p, "text", "").strip()
            )
            if is_blank_text:
                continue
            cleaned.append(p)
        if cleaned:
            parts = cleaned

    # 合并在首个非思考媒体前相邻的多个无签名普通文本 Part（如客户端分段文本列表或两条连续 model 消息合并），
    # 保证首图之前最多只有一个干净文本 Part，避免后续文本 Part 在上游触发无签名 400。
    def _is_plain_text_part(p: Any) -> bool:
        return (
            getattr(p, "thought", None) is not True
            and getattr(p, "function_call", None) is None
            and getattr(p, "function_response", None) is None
            and getattr(p, "inline_data", None) is None
            and getattr(p, "file_data", None) is None
            and getattr(p, "text", None) is not None
        )

    compact_parts: List[Any] = []
    seen_non_thought_media = False
    for p in parts:
        if getattr(p, "thought", None) is True:
            compact_parts.append(p)
            continue
        if getattr(p, "inline_data", None) is not None or getattr(p, "file_data", None) is not None:
            seen_non_thought_media = True
            compact_parts.append(p)
            continue
        if (
            not seen_non_thought_media
            and _is_plain_text_part(p)
            and compact_parts
            and _is_plain_text_part(compact_parts[-1])
            and getattr(compact_parts[-1], "thought_signature", None) is None
            and getattr(p, "thought_signature", None) is None
        ):
            prev_t = str(getattr(compact_parts[-1], "text", "") or "")
            cur_t = str(getattr(p, "text", "") or "")
            compact_parts[-1] = types.Part.from_text(text=prev_t + cur_t)
            continue
        compact_parts.append(p)
    parts = compact_parts

    first_image_bytes: Optional[bytes] = None
    first_non_thought_idx: Optional[int] = None
    for idx, p in enumerate(parts):
        if getattr(p, "thought", None) is True:
            continue
        if first_non_thought_idx is None:
            first_non_thought_idx = idx
        inline = getattr(p, "inline_data", None)
        if inline is not None and getattr(inline, "data", None):
            if first_image_bytes is None:
                first_image_bytes = inline.data
            if not getattr(p, "thought_signature", None):
                resolved_sig = image_signature_store.get(inline.data)
                if not resolved_sig:
                    resolved_sig = SKIP_VALIDATOR_SENTINEL
                    print("⚠️ [生图历史] 历史回复中的图片思考签名未在缓存命中，已自动补全官方跳过校验哨兵。")
                else:
                    print("✅ [生图历史] 已成功从缓存恢复历史生图的完整思考签名。")
                parts[idx] = _set_part_thought_signature(p, resolved_sig)
        elif getattr(p, "file_data", None) is not None:
            if not getattr(p, "thought_signature", None):
                parts[idx] = _set_part_thought_signature(p, SKIP_VALIDATOR_SENTINEL)
                print("⚠️ [生图历史] 历史回复中的外部图片 URI 思考签名缺失，已自动补全官方跳过校验哨兵。")

    if first_non_thought_idx is not None:
        first_p = parts[first_non_thought_idx]
        if _is_plain_text_part(first_p) and not getattr(first_p, "thought_signature", None):
            lead_txt = str(getattr(first_p, "text", "") or "")
            resolved_txt_sig = image_lead_text_signature_store.get(
                model_name, lead_txt, first_image_bytes=first_image_bytes
            )
            if not resolved_txt_sig:
                resolved_txt_sig = SKIP_VALIDATOR_SENTINEL
                print("⚠️ [生图历史] 历史回复中的首段文本思考签名未在缓存命中，已自动补全官方跳过校验哨兵。")
            else:
                print("✅ [生图历史] 已成功从缓存恢复历史生图首段文本的真实思考签名。")
            parts[first_non_thought_idx] = _set_part_thought_signature(first_p, resolved_txt_sig)

    return parts


def _extract_tool_response_payload(
    content: Any, *, extract_media: bool = False
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """把 OpenAI role='tool' 内容安全归一为 (function_response 字典, 可选多模态附件列表)。
    支持图片、PDF、Office/OpenDocument 文档（.docx/.pptx/.xlsx/.odt/.odp/.ods）与音频，
    自动解包 Pydantic ContentPartText / ContentPartImage，彻底杜绝 Python repr 泄漏给上游。"""
    media_items: List[Dict[str, Any]] = []
    if content is None:
        return {"result": ""}, media_items

    if isinstance(content, dict):
        return content, media_items

    if isinstance(content, list):
        text_chunks: List[str] = []
        raw_dicts: List[Any] = []
        for item in content:
            norm = normalize_content_part(item)
            if isinstance(norm, str):
                text_chunks.append(norm)
            elif isinstance(norm, dict):
                t = norm.get("type")
                if t == "text" and isinstance(norm.get("text"), str):
                    text_chunks.append(norm["text"])
                elif t == "image_url":
                    img_obj = norm.get("image_url") or {}
                    url = img_obj.get("url", "") if isinstance(img_obj, dict) else (getattr(img_obj, "url", "") or "")
                    if extract_media and isinstance(url, str) and url:
                        if url.startswith("data:"):
                            decoded = _decode_data_uri_or_b64(url)
                            if decoded:
                                raw_b, mime = decoded
                                if mime.startswith("image/"):
                                    raw_b, mime = optimize_image_bytes(raw_b, mime)
                                media_items.append(
                                    {"kind": "inline", "data": raw_b, "mime_type": mime, "display_name": ""}
                                )
                        elif url.startswith("gs://"):
                            media_items.append(
                                {"kind": "uri", "file_uri": url, "mime_type": _infer_mime_type(url), "display_name": ""}
                            )
                        elif url.startswith(("http://", "https://")):
                            fetched = fetch_remote_image(url)
                            if fetched:
                                opt_b, opt_m = optimize_image_bytes(*fetched)
                                media_items.append(
                                    {"kind": "inline", "data": opt_b, "mime_type": opt_m, "display_name": ""}
                                )
                    else:
                        text_chunks.append("[工具返回图片]")
                elif t in ("file", "document", "input_audio"):
                    if extract_media:
                        parsed_media = _extract_openai_media_part(norm, for_model_role=False)
                        if parsed_media:
                            media_items.append(parsed_media)
                        else:
                            text_chunks.append("[工具返回文件]")
                    else:
                        text_chunks.append("[工具返回文件]")
                else:
                    raw_dicts.append(norm)
            else:
                text_chunks.append(str(norm))

        if text_chunks and not raw_dicts:
            joined = "\n".join(text_chunks)
            resp_dict, _ = _extract_tool_response_payload(joined, extract_media=False)
            return resp_dict, media_items
        if media_items and not text_chunks and not raw_dicts:
            return {"result": "Multimodal content attached."}, media_items
        if raw_dicts:
            payload = raw_dicts if not text_chunks else {"text": "\n".join(text_chunks), "items": raw_dicts}
            return {"result": payload}, media_items
        return {"result": ""}, media_items

    if not isinstance(content, str):
        norm = normalize_content_part(content)
        if isinstance(norm, dict):
            return norm, media_items
        try:
            return {"result": json.dumps(norm, ensure_ascii=False)}, media_items
        except Exception:
            return {"result": str(norm)}, media_items

    s = content.strip()
    if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
        try:
            parsed = json.loads(s)
            return (parsed if isinstance(parsed, dict) else {"result": parsed}), media_items
        except json.JSONDecodeError:
            return {"result": content}, media_items
    return {"result": content}, media_items


def _coerce_tool_response(content: Any) -> Dict[str, Any]:
    """把 OpenAI 工具结果安全地转成 function_response 需要的对象。"""
    resp_dict, _ = _extract_tool_response_payload(content, extract_media=False)
    return resp_dict


def sanitize_orphan_tool_turns(messages: List[OpenAIMessage]) -> List[OpenAIMessage]:
    """自愈历史消息中因删楼层、手动中断或上下文滑窗截断产生的不配对 tool_calls / tool 消息，
    防止上游 Gemini 抛出 400 (Function call turn must be followed by function response turn)。"""
    if not messages:
        return messages

    has_any_tool = any(
        getattr(m, "role", None) == "tool" or bool(getattr(m, "tool_calls", None))
        for m in messages
    )
    if not has_any_tool:
        return messages

    out: List[OpenAIMessage] = []
    n = len(messages)
    i = 0

    while i < n:
        msg = messages[i]
        role = getattr(msg, "role", "")
        tcs = getattr(msg, "tool_calls", None)

        if role in ("assistant", "model") and isinstance(tcs, list) and len(tcs) > 0:
            # 向后穿透夹杂的 system 消息，收集紧邻的连续 tool 响应消息
            j = i + 1
            interleaved_sys: List[OpenAIMessage] = []
            matched_tools: List[OpenAIMessage] = []
            while j < n:
                nxt = messages[j]
                nxt_role = getattr(nxt, "role", "")
                if nxt_role in ("system", "developer"):
                    interleaved_sys.append(nxt)
                    j += 1
                    continue
                if nxt_role == "tool":
                    matched_tools.append(nxt)
                    j += 1
                    continue
                break

            if not matched_tools:
                # 后面没有任何 tool 响应（例如中途手动停止后直接继续聊天）：平滑降级为普通文本历史
                summary_lines = []
                orig_text = _message_text(msg.content)
                if orig_text:
                    summary_lines.append(orig_text)
                for tc in tcs:
                    fn = (tc or {}).get("function") or {}
                    summary_lines.append(
                        f"[已中断的工具调用 · {fn.get('name') or 'tool'}({fn.get('arguments') or '{}'})]"
                    )
                downgraded = msg.model_copy(
                    update={
                        "content": "\n".join(summary_lines),
                        "tool_calls": None,
                        "extra_content": None,
                        "reasoning_content": None,
                    }
                )
                out.append(downgraded)
                out.extend(interleaved_sys)
                i = j
                continue

            # 存在 tool 响应：对齐每一个 tool_call，若有并行调用缺失响应则自动补齐占位结果
            expected_calls: List[Tuple[str, str]] = []
            for idx_tc, tc in enumerate(tcs):
                raw_id = str((tc or {}).get("id") or f"call_auto_{i}_{idx_tc}")
                norm_id = raw_id.partition(LEGACY_THOUGHT_SEP)[0]
                fn_name = str(((tc or {}).get("function") or {}).get("name") or "unknown")
                expected_calls.append((norm_id, fn_name))

            by_id: Dict[str, List[OpenAIMessage]] = {}
            unmatched_queue: List[OpenAIMessage] = []
            expected_id_set = {cid for cid, _ in expected_calls}
            for tm in matched_tools:
                tid = str(getattr(tm, "tool_call_id", "") or "").partition(LEGACY_THOUGHT_SEP)[0]
                if tid and tid in expected_id_set:
                    by_id.setdefault(tid, []).append(tm)
                else:
                    unmatched_queue.append(tm)

            aligned_tools: List[OpenAIMessage] = []
            for exp_id, exp_name in expected_calls:
                bucket = by_id.get(exp_id)
                if bucket:
                    tm_pick = bucket.pop(0)
                    if not getattr(tm_pick, "name", None) and exp_name:
                        tm_pick = tm_pick.model_copy(update={"name": exp_name})
                    aligned_tools.append(tm_pick)
                elif unmatched_queue:
                    tm_pick = unmatched_queue.pop(0)
                    aligned_tools.append(
                        tm_pick.model_copy(update={"tool_call_id": exp_id, "name": exp_name})
                    )
                else:
                    aligned_tools.append(
                        OpenAIMessage(
                            role="tool",
                            tool_call_id=exp_id,
                            name=exp_name,
                            content='{"status": "skipped", "note": "No tool output recorded in history."}',
                        )
                    )

            out.append(msg)
            out.extend(interleaved_sys)
            out.extend(aligned_tools)
            # 多余未配对（或重复 ID 溢出）的孤立 tool 消息降级为普通文本观测
            leftover_tools: List[OpenAIMessage] = []
            for bucket in by_id.values():
                leftover_tools.extend(bucket)
            leftover_tools.extend(unmatched_queue)
            for extra_tm in leftover_tools:
                t_body = _message_text(extra_tm.content)
                out.append(
                    OpenAIMessage(
                        role="user",
                        content=f"[工具执行结果 · {getattr(extra_tm, 'name', None) or 'tool'}]\n{t_body}",
                    )
                )
            i = j
            continue

        if role == "tool":
            # 前面没有对应 assistant.tool_calls 的孤立 tool 消息（常见于长对话上下文滑窗截断开头）
            t_body = _message_text(msg.content)
            out.append(
                OpenAIMessage(
                    role="user",
                    content=f"[工具执行结果 · {getattr(msg, 'name', None) or 'tool'}]\n{t_body}",
                )
            )
            i += 1
            continue

        out.append(msg)
        i += 1

    return out


def _is_standalone_model_turn(messages: List[Any], idx: int) -> bool:
    """仅当 idx 处的 model 消息前后均无紧邻的其他 model 消息（跳过 system/developer），
    且其后至少存在一条非 system 消息（排除末尾预填充/未完结轮次）时返回 True。"""
    prev_role = None
    for j in range(idx - 1, -1, -1):
        m = messages[j]
        r = m.get("role") if isinstance(m, dict) else getattr(m, "role", None)
        if r in ("system", "developer"):
            continue
        prev_role = r
        break
    if prev_role in ("assistant", "model"):
        return False

    next_role = None
    for j in range(idx + 1, len(messages)):
        m = messages[j]
        r = m.get("role") if isinstance(m, dict) else getattr(m, "role", None)
        if r in ("system", "developer"):
            continue
        next_role = r
        break
    if next_role is None or next_role in ("assistant", "model"):
        return False
    return True


def _strip_midturn_text_signatures(parts: List[Any]) -> List[Any]:
    """在合并两条相邻 model 消息前，清理前一段普通文本上的思考签名（保留图片/工具必需签名），
    避免合并后签名落在轮次中间位置或留下无签名的孤立 thought Part。"""
    cleaned: List[Any] = []
    stripped_any = False
    for p in parts:
        is_protected = (
            getattr(p, "function_call", None) is not None
            or getattr(p, "function_response", None) is not None
            or getattr(p, "inline_data", None) is not None
            or getattr(p, "file_data", None) is not None
        )
        if not is_protected and getattr(p, "thought_signature", None) is not None:
            stripped_any = True
            txt = getattr(p, "text", None)
            is_th = getattr(p, "thought", None) is True
            # 纯签名占位空文本 Part 直接丢弃，普通文本清除 thought_signature
            if not is_th and (txt is None or txt == ""):
                continue
            try:
                p = p.model_copy(update={"thought_signature": None})
            except Exception:
                try:
                    setattr(p, "thought_signature", None)
                except Exception:
                    pass
        cleaned.append(p)
    if stripped_any and not any(getattr(p, "thought_signature", None) is not None for p in cleaned):
        cleaned = [p for p in cleaned if getattr(p, "thought", None) is not True]
    return cleaned


def create_gemini_prompt(
    messages: List[OpenAIMessage],
    model_name: str = "",
    *,
    allow_text_sig_cache: bool = True,
) -> List[types.Content]:
    """OpenAI 消息 → Gemini contents。"""
    print("🔄 [消息转换] 正在将 OpenAI 格式消息转换为 Gemini contents。")
    messages = sanitize_orphan_tool_turns(messages)
    require_sig = _requires_signature(model_name)
    is_image_sig_model = _is_image_signature_model(model_name)
    raw_gemini_messages = []
    tool_sig_fallback_cnt = [0]
    tool_name_by_id = {}
    for prior in messages:
        for tool_call in (getattr(prior, "tool_calls", None) or []):
            call_id = str(tool_call.get("id") or "")
            call_name = str((tool_call.get("function") or {}).get("name") or "")
            if call_id and call_name:
                tool_name_by_id[call_id] = call_name
                tool_name_by_id[call_id.partition(LEGACY_THOUGHT_SEP)[0]] = call_name

    for idx, message in enumerate(messages):
        role = message.role
        if role in ("system", "developer"):
            continue

        parts = []
        current_gemini_role = ""

        if role == "tool":
            tool_call_id_str = message.tool_call_id or ""
            real_tool_id = tool_call_id_str.partition(LEGACY_THOUGHT_SEP)[0]
            function_name = message.name or tool_name_by_id.get(tool_call_id_str) or tool_name_by_id.get(real_tool_id)

            if not function_name:
                mock_text = f"[System Observation - Tool Result]:\n{_message_text(message.content) or message.content}"
                parts.append(types.Part.from_text(text=mock_text))
                current_gemini_role = "user"
            else:
                tool_output_data, fr_media_items = _extract_tool_response_payload(
                    message.content, extract_media=True
                )

                func_resp_kwargs = {"name": function_name, "response": tool_output_data}
                if _should_emit_tool_id(real_tool_id):
                    func_resp_kwargs["id"] = real_tool_id

                fr_parts = []
                if fr_media_items and hasattr(types, "FunctionResponsePart"):
                    for m_item in fr_media_items:
                        try:
                            m_kind = m_item.get("kind")
                            m_mime = m_item.get("mime_type") or "application/octet-stream"
                            m_name = m_item.get("display_name") or ""
                            if m_kind == "inline" and hasattr(types, "FunctionResponseBlob"):
                                blob_kw: Dict[str, Any] = {"mime_type": m_mime, "data": m_item["data"]}
                                if m_name:
                                    blob_kw["display_name"] = m_name
                                fr_parts.append(
                                    types.FunctionResponsePart(inline_data=types.FunctionResponseBlob(**blob_kw))
                                )
                            elif m_kind == "uri" and hasattr(types, "FunctionResponseFileData"):
                                fd_kw: Dict[str, Any] = {"file_uri": m_item["file_uri"], "mime_type": m_mime}
                                if m_name:
                                    fd_kw["display_name"] = m_name
                                fr_parts.append(
                                    types.FunctionResponsePart(file_data=types.FunctionResponseFileData(**fd_kw))
                                )
                        except Exception:
                            pass
                if fr_parts:
                    func_resp_kwargs["parts"] = fr_parts

                try:
                    resp_part = types.Part(
                        function_response=types.FunctionResponse(**func_resp_kwargs))
                except Exception as e:
                    if "parts" in func_resp_kwargs:
                        func_resp_kwargs.pop("parts", None)
                        try:
                            resp_part = types.Part(
                                function_response=types.FunctionResponse(**func_resp_kwargs))
                        except Exception as e2:
                            print(f"⚠️ [工具调用] 构造 FunctionResponse 失败，将回退为基础形式：{e2}")
                            resp_part = types.Part.from_function_response(name=function_name, response=tool_output_data)
                    else:
                        print(f"⚠️ [工具调用] 构造 FunctionResponse 失败，将回退为基础形式：{e}")
                        resp_part = types.Part.from_function_response(name=function_name, response=tool_output_data)

                parts.append(resp_part)
                current_gemini_role = "user"

        elif role in ("assistant", "model") and message.tool_calls:
            current_gemini_role = "model"
            tool_parts = []
            for tool_index, tool_call in enumerate(message.tool_calls):
                function_call_data = tool_call.get("function", {})
                function_name = function_call_data.get("name", "unknown")
                arguments_str = function_call_data.get("arguments", "{}")
                tool_call_id_str = tool_call.get("id", "") or ""

                try:
                    parsed_arguments = json.loads(arguments_str) if isinstance(arguments_str, str) else (arguments_str or {})
                except json.JSONDecodeError:
                    parsed_arguments = {}

                explicit_sig, _ = signature_from_extra(tool_call)
                real_tool_id, thought_sig_bytes = resolve_tool_call_signature(
                    tool_call_id_str,
                    require_signature=(require_sig and tool_index == 0),
                    explicit_signature=explicit_sig,
                    explicit_unsigned=tool_index > 0,
                    fallback_counter=tool_sig_fallback_cnt,
                )

                fc_kwargs = {"name": function_name, "args": parsed_arguments}
                if _should_emit_tool_id(real_tool_id):
                    fc_kwargs["id"] = real_tool_id

                try:
                    part_kwargs = {"function_call": types.FunctionCall(**fc_kwargs)}
                    if thought_sig_bytes:
                        part_kwargs["thought_signature"] = thought_sig_bytes
                    fc_part = types.Part(**part_kwargs)
                except Exception as e:
                    print(f"⚠️ [工具调用] 构造 FunctionCall 失败，将回退为基础形式：{e}")
                    fc_part = types.Part.from_function_call(name=function_name, args=parsed_arguments)
                    if thought_sig_bytes:
                        try:
                            fc_part = fc_part.model_copy(update={"thought_signature": thought_sig_bytes})
                        except Exception:
                            pass
                tool_parts.append(fc_part)

            ordinary_parts = ordinary_parts_from_extra(message)
            if ordinary_parts is not None:
                msg_sig_chk, _ = signature_from_extra(message)
                has_any_ord_sig = any(getattr(ep, "thought_signature", None) for ep in ordinary_parts) or bool(msg_sig_chk)
                if not has_any_ord_sig:
                    ordinary_parts = [ep for ep in ordinary_parts if not getattr(ep, "thought", None)]
            if ordinary_parts is None:
                ordinary_parts = []
                message_sig, signature_kind = signature_from_extra(message)
                reasoning = getattr(message, "reasoning_content", None)
                # 仅当客户端完整保留了本条消息的加密思考签名时才回放 thought=True 块，防止无签名思考块触发 400
                if reasoning and message_sig:
                    ordinary_parts.append(types.Part(text=reasoning, thought=True))
                if isinstance(message.content, str) and message.content:
                    image_parts, clean_text = _extract_markdown_images_to_parts(
                        message.content, for_model_role=True
                    )
                    if clean_text:
                        ordinary_parts.append(types.Part.from_text(text=clean_text))
                    ordinary_parts.extend(image_parts)
                elif isinstance(message.content, list):
                    for part_item in message.content:
                        part_item = normalize_content_part(part_item)
                        if isinstance(part_item, dict) and part_item.get("type") == "text":
                            txt_c = part_item.get("text", "")
                            if txt_c:
                                img_ps, clean_t = _extract_markdown_images_to_parts(txt_c, for_model_role=True)
                                if clean_t:
                                    ordinary_parts.append(types.Part.from_text(text=clean_t))
                                ordinary_parts.extend(img_ps)

                if message_sig:
                    target = None
                    if signature_kind == "thought":
                        target = next((p for p in reversed(ordinary_parts) if getattr(p, "thought", None)), None)
                    elif signature_kind == "text":
                        target = next((p for p in reversed(ordinary_parts)
                                       if getattr(p, "text", None) is not None and not getattr(p, "thought", None)), None)
                    if target is None and signature_kind != "signature_only":
                        target = ordinary_parts[-1] if ordinary_parts else None
                    if target is not None:
                        ordinary_parts[ordinary_parts.index(target)] = target.model_copy(
                            update={"thought_signature": message_sig})
                    else:
                        ordinary_parts.append(types.Part(text="", thought_signature=message_sig))

            google_extra = _extra_google(message)
            part_order = google_extra.get("part_order")
            if isinstance(part_order, list):
                ordered, used_tools, used_ordinary = [], set(), set()
                for item in part_order:
                    if isinstance(item, dict) and item.get("type") == "tool_call":
                        i = item.get("index")
                        if isinstance(i, int) and 0 <= i < len(tool_parts):
                            ordered.append(tool_parts[i])
                            used_tools.add(i)
                    elif isinstance(item, dict) and item.get("type") == "ordinary":
                        i = item.get("index")
                        if isinstance(i, int) and 0 <= i < len(ordinary_parts):
                            ordered.append(ordinary_parts[i])
                            used_ordinary.add(i)
                ordered.extend(p for i, p in enumerate(ordinary_parts) if i not in used_ordinary)
                ordered.extend(p for i, p in enumerate(tool_parts) if i not in used_tools)
            else:
                # 严格遵守 Gemini 生成因果拓扑：先输出思考/正文 (ordinary_parts)，最后发起函数调用 (tool_parts)！
                ordered = list(ordinary_parts) + list(tool_parts)

            # 当本轮包含 function_call 且首个 function_call 已携带签名时，清理前面非思考普通文本块上的重复签名（防双签名冲突）
            has_signed_fc = any(
                getattr(p_chk, "function_call", None) is not None and getattr(p_chk, "thought_signature", None)
                for p_chk in ordered
            )
            if has_signed_fc:
                for idx_ord, p_ord in enumerate(ordered):
                    if (
                        getattr(p_ord, "function_call", None) is None
                        and not getattr(p_ord, "thought", None)
                        and getattr(p_ord, "inline_data", None) is None
                        and getattr(p_ord, "thought_signature", None)
                    ):
                        try:
                            ordered[idx_ord] = p_ord.model_copy(update={"thought_signature": None})
                        except Exception:
                            pass
            parts.extend(ordered)
        else:
            message_sig, signature_kind = signature_from_extra(message)
            reasoning = getattr(message, "reasoning_content", None)
            if message.content is None and not (reasoning and message_sig) and not message_sig:
                continue

            current_gemini_role = role
            if current_gemini_role in ("assistant", "model"):
                current_gemini_role = "model"
            if current_gemini_role not in SUPPORTED_ROLES:
                current_gemini_role = "user"
            is_model_turn = (current_gemini_role == "model")

            exact_ordinary_parts = ordinary_parts_from_extra(message) if is_model_turn else None
            if exact_ordinary_parts is not None:
                has_any_part_sig = any(getattr(ep, "thought_signature", None) for ep in exact_ordinary_parts) or bool(message_sig)
                if not has_any_part_sig:
                    exact_ordinary_parts = [ep for ep in exact_ordinary_parts if not getattr(ep, "thought", None)]
                parts.extend(exact_ordinary_parts)

            if reasoning and exact_ordinary_parts is None and is_model_turn and message_sig:
                parts.append(types.Part(text=reasoning, thought=True))

            if exact_ordinary_parts is None and isinstance(message.content, str):
                parts.extend(
                    _split_markdown_text_and_images_to_parts(
                        message.content,
                        for_model_role=is_model_turn,
                        strip_safety_html=(is_model_turn and is_image_sig_model),
                    )
                )

            elif exact_ordinary_parts is None and isinstance(message.content, list):
                for part_item in message.content:
                    part_item = normalize_content_part(part_item)
                    if not isinstance(part_item, dict):
                        text_attr = getattr(part_item, "text", None)
                        if isinstance(text_attr, str):
                            parts.append(types.Part.from_text(text=text_attr))
                        continue

                    if part_item.get("type") == "text":
                        text_content = part_item.get("text", "\n")
                        parts.extend(
                            _split_markdown_text_and_images_to_parts(
                                text_content,
                                for_model_role=is_model_turn,
                                strip_safety_html=(is_model_turn and is_image_sig_model),
                            )
                        )

                    elif part_item.get("type") == "image_url":
                        img_url_data = part_item.get("image_url") or {}
                        if isinstance(img_url_data, dict):
                            image_url = img_url_data.get("url", "")
                        else:
                            image_url = getattr(img_url_data, "url", "") or ""

                        if image_url.startswith("data:"):
                            mime_match = re.match(r"data:([^;]+);base64,(.+)", image_url, re.DOTALL)
                            if mime_match:
                                mime_type, b64_data = mime_match.groups()
                                mime_norm = mime_type.split(";")[0].strip().lower()
                                raw_bytes = base64.b64decode(b64_data)
                                if not mime_norm.startswith("image/"):
                                    parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime_norm))
                                elif is_model_turn:
                                    sig = image_signature_store.get(raw_bytes)
                                    if sig:
                                        img_part = types.Part.from_bytes(data=raw_bytes, mime_type=mime_norm)
                                    else:
                                        opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_norm)
                                        sig = image_signature_store.get(opt_bytes)
                                        img_part = types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime)
                                    if sig:
                                        try:
                                            img_part = img_part.model_copy(update={"thought_signature": sig})
                                        except Exception:
                                            setattr(img_part, "thought_signature", sig)
                                    parts.append(img_part)
                                else:
                                    opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_norm)
                                    parts.append(types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime))
                        elif image_url.startswith("gs://"):
                            parts.append(types.Part.from_uri(file_uri=image_url, mime_type=_infer_mime_type(image_url)))
                        elif image_url.startswith(("http://", "https://")):
                            fetched = fetch_remote_image(image_url)
                            if fetched:
                                img_bytes, mime_type = fetched
                                if is_model_turn:
                                    sig = image_signature_store.get(img_bytes)
                                    if sig:
                                        img_part = types.Part.from_bytes(data=img_bytes, mime_type=mime_type)
                                    else:
                                        opt_bytes, opt_mime = optimize_image_bytes(img_bytes, mime_type)
                                        sig = image_signature_store.get(opt_bytes)
                                        img_part = types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime)
                                    if sig:
                                        try:
                                            img_part = img_part.model_copy(update={"thought_signature": sig})
                                        except Exception:
                                            setattr(img_part, "thought_signature", sig)
                                else:
                                    opt_bytes, opt_mime = optimize_image_bytes(img_bytes, mime_type)
                                    img_part = types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime)
                                parts.append(img_part)

                    elif part_item.get("type") in ("file", "document", "input_audio"):
                        media = _extract_openai_media_part(part_item, for_model_role=is_model_turn)
                        if media:
                            if media["kind"] == "inline":
                                parts.append(types.Part.from_bytes(data=media["data"], mime_type=media["mime_type"]))
                            elif media["kind"] == "uri":
                                parts.append(
                                    types.Part.from_uri(file_uri=media["file_uri"], mime_type=media["mime_type"])
                                )

            if (
                allow_text_sig_cache
                and is_model_turn
                and require_sig
                and message_sig is None
                and exact_ordinary_parts is None
                and not getattr(message, "_is_prefill_stub", False)
                and _is_standalone_model_turn(messages, idx)
                and parts
                and all(getattr(p, "inline_data", None) is None and getattr(p, "file_data", None) is None for p in parts)
            ):
                cached_sig, cached_kind = text_signature_store.get(model_name, _message_text(message.content))
                if cached_sig:
                    message_sig = cached_sig
                    signature_kind = cached_kind or "text"

            if message_sig and exact_ordinary_parts is None and signature_kind != "image":
                target = None
                if signature_kind == "thought":
                    target = next((p for p in reversed(parts) if getattr(p, "thought", None)), None)
                elif signature_kind == "text":
                    _text_search_seq = parts if is_image_sig_model else reversed(parts)
                    target = next((p for p in _text_search_seq
                                   if getattr(p, "text", None) is not None and not getattr(p, "thought", None)), None)
                if target is None and signature_kind != "signature_only":
                    target = parts[-1] if parts else None
                if target is None:
                    parts.append(types.Part(text="", thought_signature=message_sig))
                else:
                    parts[parts.index(target)] = target.model_copy(update={"thought_signature": message_sig})

        if not parts:
            continue

        if current_gemini_role == "model" and not is_image_sig_model:
            for p_idx, p in enumerate(parts):
                inline = getattr(p, "inline_data", None)
                if inline is not None and getattr(inline, "data", None):
                    if not getattr(p, "thought_signature", None):
                        resolved_sig = image_signature_store.get(inline.data)
                        if not resolved_sig and require_sig:
                            resolved_sig = SKIP_VALIDATOR_SENTINEL
                            print("⚠️ [生图历史] 历史回复中的图片思考签名未在缓存命中，已自动补全官方跳过校验哨兵。")
                        elif resolved_sig:
                            print("✅ [生图历史] 已成功从缓存恢复历史生图的完整思考签名。")
                        if resolved_sig:
                            try:
                                parts[p_idx] = p.model_copy(update={"thought_signature": resolved_sig})
                            except Exception:
                                try:
                                    setattr(parts[p_idx], "thought_signature", resolved_sig)
                                except Exception:
                                    pass

        raw_gemini_messages.append(types.Content(role=current_gemini_role, parts=parts))

    def _is_text_only(content: types.Content) -> bool:
        for p in content.parts or []:
            if getattr(p, "function_call", None) is not None:
                return False
            if getattr(p, "function_response", None) is not None:
                return False
            if getattr(p, "inline_data", None) is not None:
                return False
            if getattr(p, "file_data", None) is not None:
                return False
            if getattr(p, "text", None) is None:
                return False
        return True

    def _is_function_response_only(content: types.Content) -> bool:
        return bool(content.parts) and all(
            getattr(p, "function_response", None) is not None for p in content.parts)

    def _has_function_call(content: types.Content) -> bool:
        return any(getattr(p, "function_call", None) is not None for p in (content.parts or []))

    merged_messages = []
    for msg in raw_gemini_messages:
        if merged_messages and merged_messages[-1].role == msg.role:
            previous = merged_messages[-1]
            previous_is_results = _is_function_response_only(previous)
            current_is_results = _is_function_response_only(msg)
            if previous_is_results != current_is_results or _has_function_call(previous):
                merged_messages.append(msg)
                continue
            if previous.role == "model" and not is_image_sig_model:
                previous.parts[:] = _strip_midturn_text_signatures(previous.parts)
            if previous.parts and _is_text_only(previous) and _is_text_only(msg):
                previous.parts.append(types.Part.from_text(text="\n\n"))
            previous.parts.extend(msg.parts)
        else:
            merged_messages.append(msg)

    if is_image_sig_model:
        for _merged_msg in merged_messages:
            if _merged_msg.role == "model":
                _merged_msg.parts[:] = _ensure_image_model_turn_signatures(_merged_msg.parts, model_name)

    if not merged_messages:
        merged_messages.append(types.Content(role="user", parts=[types.Part.from_text(text="继续")]))

    if tool_sig_fallback_cnt[0] > 0:
        print(f"ℹ️ [工具历史] 已为历史记录中 {tool_sig_fallback_cnt[0]} 处旧工具调用自动补全官方免校验哨兵（请求不受影响）。")

    return merged_messages


def _rating_fields(r: Any) -> Tuple[str, str, Optional[float], Optional[float]]:
    def _enum_name(v):
        return getattr(v, "name", None) or (str(v) if v is not None else "")

    if isinstance(r, dict):
        cat = str(r.get("category") or "")
        prob = str(r.get("probability") or "")
        ps, ss = r.get("probabilityScore"), r.get("severityScore")
    else:
        cat = _enum_name(getattr(r, "category", None))
        prob = _enum_name(getattr(r, "probability", None))
        ps, ss = getattr(r, "probability_score", None), getattr(r, "severity_score", None)
    cat = cat.replace("HARM_CATEGORY_", "").replace("_", " ").title()
    return cat, prob, (ps if isinstance(ps, (int, float)) else None), (ss if isinstance(ss, (int, float)) else None)


def _create_safety_ratings_html(safety_ratings: list) -> str:
    if not safety_ratings:
        return ""
    normalized = [_rating_fields(r) for r in safety_ratings]
    highest = max(normalized, key=lambda t: t[2] if t[2] is not None else -1.0)
    highest_score = highest[2] if highest[2] is not None else -1.0

    if highest_score < 0:
        color = "#888"
    elif highest_score <= 0.33:
        color = "#0f8"
    elif highest_score <= 0.66:
        color = "yellow"
    else:
        color = "#bf555d"

    def _fmt(cat, prob, ps, ss):
        ps_s = f"{ps:.7f}" if ps is not None else "None"
        ss_s = f"{ss:.8f}" if ss is not None else "None"
        return f"{cat}: {prob} (Score: {ps_s}, Severity: {ss_s})"

    summary_line = _fmt(*highest)
    all_ratings_str = "\n".join(_fmt(*t) for t in normalized)

    css_style = "<style>.cb{border:1px solid #444;margin:10px;border-radius:4px;background:#111}.cb summary{padding:8px;cursor:pointer;background:#222}.cb pre{margin:0;padding:10px;border-top:1px solid #444;white-space:pre-wrap}</style>"
    html_output = (
        f"{css_style}"
        f"<details class='cb'>"
        f"<summary style='color:{color}'>{summary_line} ▼</summary>"
        f"<pre>\n--- Safety Ratings ---\n{all_ratings_str}\n</pre>"
        f"</details>"
    )
    return html_output


def _convert_image_to_markdown(image_data: bytes, mime_type: str) -> str:
    try:
        b64_data = base64.b64encode(image_data).decode("utf-8")
        data_url = f"data:{mime_type};base64,{b64_data}"
        return f"![Image]({data_url})"
    except Exception as e:
        print(f"⚠️ [图片处理] 将 Gemini 图片转换为 Markdown 失败：{e}")
        return "[Image could not be displayed]"


def parse_gemini_response_for_reasoning_and_content(gemini_response_candidate: Any) -> Tuple[str, str]:
    reasoning_text_parts = []
    normal_text_parts = []
    candidate_part_text = ""
    if hasattr(gemini_response_candidate, "text") and gemini_response_candidate.text is not None:
        candidate_part_text = str(gemini_response_candidate.text)

    gemini_candidate_content = None
    if hasattr(gemini_response_candidate, "content"):
        gemini_candidate_content = gemini_response_candidate.content

    if gemini_candidate_content and hasattr(gemini_candidate_content, "parts") and gemini_candidate_content.parts:
        for part_item in gemini_candidate_content.parts:
            if hasattr(part_item, "function_call") and part_item.function_call is not None:
                continue

            part_is_thought = hasattr(part_item, "thought") and part_item.thought is True

            part_text = ""
            if hasattr(part_item, "text") and part_item.text is not None:
                part_text = str(part_item.text)
            elif hasattr(part_item, "inline_data") and part_item.inline_data is not None:
                inline_data = part_item.inline_data
                if hasattr(inline_data, "data") and hasattr(inline_data, "mime_type"):
                    image_bytes = inline_data.data
                    mime_type = inline_data.mime_type
                    if not part_is_thought:
                        sig = getattr(part_item, "thought_signature", None) or getattr(gemini_response_candidate, "thought_signature", None)
                        if sig and image_bytes:
                            image_signature_store.put(image_bytes, sig)
                    part_text = _convert_image_to_markdown(image_bytes, mime_type)
            elif hasattr(part_item, "file_data") and part_item.file_data is not None:
                file_data = part_item.file_data
                if hasattr(file_data, "file_uri"):
                    file_uri = file_data.file_uri
                    part_text = f"![Image]({file_uri})"

            if part_is_thought:
                reasoning_text_parts.append(part_text)
            elif part_text:
                normal_text_parts.append(part_text)

    elif candidate_part_text:
        normal_text_parts.append(candidate_part_text)
    elif gemini_candidate_content and hasattr(gemini_candidate_content, "text") and gemini_candidate_content.text is not None:
        normal_text_parts.append(str(gemini_candidate_content.text))
    elif hasattr(gemini_response_candidate, "text") and gemini_response_candidate.text is not None and not gemini_candidate_content:
        normal_text_parts.append(str(gemini_response_candidate.text))

    return "".join(reasoning_text_parts), "".join(normal_text_parts)


def process_gemini_response_to_openai_dict(
    gemini_response_obj: Any,
    request_model_str: str,
    synthetic_tool_name: str = "",
    prefill_text: str = "",
    *,
    allow_text_sig_cache: bool = True,
) -> Dict[str, Any]:
    choices = []
    response_timestamp = int(time.time())
    base_id = make_bad_woman_response_id(
        default_prefix="chatcmpl",
        sandbox_enabled=bool(synthetic_tool_name),
    )

    if hasattr(gemini_response_obj, "candidates") and gemini_response_obj.candidates:
        for i, candidate in enumerate(gemini_response_obj.candidates):
            message_payload = {"role": "assistant"}

            raw_finish_reason = getattr(candidate, "finish_reason", None)
            openai_finish_reason = "stop"
            if raw_finish_reason:
                if hasattr(raw_finish_reason, "name"):
                    raw_gemini_finish_reason_str = raw_finish_reason.name.upper()
                else:
                    raw_gemini_finish_reason_str = str(raw_finish_reason).upper()

                if raw_gemini_finish_reason_str == "STOP":
                    openai_finish_reason = "stop"
                elif raw_gemini_finish_reason_str in (
                    "MAX_TOKENS",
                    "CONTINUATION",
                    "MALFORMED_FUNCTION_CALL",
                    "MALFORMED_RESPONSE",
                    "UNEXPECTED_TOOL_CALL",
                ):
                    openai_finish_reason = "length"
                elif raw_gemini_finish_reason_str in (
                    "SAFETY",
                    "PROHIBITED_CONTENT",
                    "RECITATION",
                    "BLOCKLIST",
                    "SPII",
                    "IMAGE_SAFETY",
                    "MODEL_ARMOR",
                ):
                    openai_finish_reason = "content_filter"
                elif raw_gemini_finish_reason_str in ["TOOL_CODE", "FUNCTION_CALL"]:
                    openai_finish_reason = "tool_calls"

            parts_in_order = list(getattr(getattr(candidate, "content", None), "parts", None) or [])
            reasoning_str, normal_content_str = parse_gemini_response_for_reasoning_and_content(candidate)

            # 预扫描是否命中了合成输出工具
            synthetic_texts: List[str] = []
            synthetic_halted_reasons: List[str] = []
            synthetic_hit = False
            if synthetic_tool_name:
                for p_chk in parts_in_order:
                    fc_chk = getattr(p_chk, "function_call", None)
                    if fc_chk is not None and getattr(fc_chk, "name", "") == synthetic_tool_name:
                        synthetic_hit = True
                        extracted = extract_synthetic_content(
                            getattr(fc_chk, "args", None),
                            emit_tool_name=synthetic_tool_name,
                            prefill_text=prefill_text,
                            halted_out=synthetic_halted_reasons,
                        )
                        if extracted:
                            synthetic_texts.append(extracted)
            if synthetic_hit:
                # 单一事实来源（防拼接）：使用合成工具提取出的 content 覆盖普通文本，保留 reasoning_str
                normal_content_str = "".join(synthetic_texts)
                if synthetic_halted_reasons and normal_content_str.strip() and openai_finish_reason == "length":
                    # 长度是被正文后面的跑飞尾巴烧完的，正文已完整清理，按正常 stop 交付避免前端误报 max_tokens
                    print(f"⚠️ [抗截断保护] 非流式/假流式已切除正文尾部跑飞内容（{synthetic_halted_reasons[0]}），恢复 finish_reason=stop。")
                    openai_finish_reason = "stop"

            clean_text_before_safety = normal_content_str
            if app_state.get_setting("safety_score", app_config.SAFETY_SCORE) and hasattr(candidate, "safety_ratings") and candidate.safety_ratings:
                normal_content_str += _create_safety_ratings_html(candidate.safety_ratings)

            has_inline_media = any(
                getattr(p_m, "inline_data", None) is not None or getattr(p_m, "file_data", None) is not None
                for p_m in parts_in_order
            )

            tool_index = 0
            ordinary_metadata = []
            order_descriptors = []
            message_signature = None
            message_signature_kind = None
            is_image_response_model = _is_image_signature_model(request_model_str)
            img_lead_text_chunks: List[str] = []
            img_lead_text_sig: Optional[bytes] = None
            seen_non_thought_media = False
            first_resp_image_bytes: Optional[bytes] = None
            first_resp_image_opt_bytes: Optional[bytes] = None
            turn_any_sig: Optional[bytes] = next(
                (_signature_bytes(p_s, getattr(p_s, "function_call", None)) for p_s in parts_in_order if _signature_bytes(p_s, getattr(p_s, "function_call", None))),
                None,
            )
            trailing_sig_only: Optional[bytes] = next(
                (
                    _signature_bytes(p_c)
                    for p_c in reversed(parts_in_order)
                    if getattr(p_c, "function_call", None) is None
                    and getattr(p_c, "inline_data", None) is None
                    and getattr(p_c, "file_data", None) is None
                    and getattr(p_c, "thought", None) is not True
                    and (getattr(p_c, "text", None) in (None, ""))
                    and _signature_bytes(p_c)
                ),
                None,
            )
            for part in parts_in_order:
                fc = getattr(part, "function_call", None)
                sig = _signature_bytes(part, fc)
                if fc is not None:
                    if synthetic_tool_name and getattr(fc, "name", "") == synthetic_tool_name:
                        synth_piece = extract_synthetic_content(
                            getattr(fc, "args", None),
                            emit_tool_name=synthetic_tool_name,
                            prefill_text=prefill_text,
                        )
                        ordinary_index = len(ordinary_metadata)
                        ordinary_metadata.append(ordinary_part_metadata("text", synth_piece, sig))
                        order_descriptors.append({"type": "ordinary", "index": ordinary_index})
                        if sig:
                            message_signature = sig
                            message_signature_kind = "text"
                        continue
                    # 若本轮前面的思考/文本/合成工具携带了真实签名，而首个真实工具无签名，直接继承真实签名
                    if sig is None and tool_index == 0 and turn_any_sig is not None:
                        sig = turn_any_sig
                        part = part.model_copy(update={"thought_signature": sig})
                    missing_state = (
                        SignatureState.UNSIGNED_FOLLOWER
                        if tool_index > 0
                        else SignatureState.NO_THOUGHT
                    )
                    tool_call_id = build_tool_call_id(fc, part, missing_state=missing_state)
                    tool_payload = {
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": fc.name,
                            "arguments": json.dumps(fc.args or {}, ensure_ascii=False)
                        }
                    }
                    extra = thought_signature_extra(sig)
                    if extra:
                        tool_payload["extra_content"] = extra
                    message_payload.setdefault("tool_calls", []).append(tool_payload)
                    order_descriptors.append({"type": "tool_call", "index": tool_index})
                    tool_index += 1
                    openai_finish_reason = "tool_calls"
                    continue

                is_thought = getattr(part, "thought", None) is True
                if synthetic_hit and not is_thought and getattr(part, "inline_data", None) is None and getattr(part, "file_data", None) is None:
                    # 合成工具命中时，跳过普通多嘴文本 Part，但保留纯签名 Part
                    if sig:
                        message_signature = sig
                        message_signature_kind = "text"
                    continue

                text_value = getattr(part, "text", None)
                is_media_part = False
                if text_value is None and getattr(part, "inline_data", None) is not None:
                    is_media_part = True
                    inline = part.inline_data
                    text_value = _convert_image_to_markdown(inline.data, inline.mime_type)
                    if not is_thought:
                        seen_non_thought_media = True
                        if getattr(inline, "data", None):
                            img_sig = sig or getattr(candidate, "thought_signature", None) or trailing_sig_only
                            opt_b = None
                            if img_sig:
                                image_signature_store.put(inline.data, img_sig)
                                try:
                                    opt_b, _ = optimize_image_bytes(inline.data, inline.mime_type)
                                    if opt_b != inline.data:
                                        image_signature_store.put(opt_b, img_sig)
                                except Exception:
                                    opt_b = None
                            if first_resp_image_bytes is None:
                                first_resp_image_bytes = inline.data
                                first_resp_image_opt_bytes = opt_b
                elif text_value is None and getattr(part, "file_data", None) is not None:
                    is_media_part = True
                    if not is_thought:
                        seen_non_thought_media = True
                    text_value = f"![Image]({part.file_data.file_uri})"
                text_value = "" if text_value is None else str(text_value)

                if is_image_response_model and not is_thought and not is_media_part and not seen_non_thought_media:
                    if text_value:
                        img_lead_text_chunks.append(text_value)
                    if sig and img_lead_text_sig is None:
                        img_lead_text_sig = sig

                if is_thought:
                    ordinary_kind = "thought"
                elif is_media_part:
                    ordinary_kind = "image"
                elif text_value == "" and sig:
                    ordinary_kind = "signature_only"
                else:
                    ordinary_kind = "text"
                ordinary_index = len(ordinary_metadata)
                ordinary_metadata.append(ordinary_part_metadata(ordinary_kind, text_value, sig))
                order_descriptors.append({"type": "ordinary", "index": ordinary_index})
                if sig:
                    if is_media_part and message_signature is not None and message_signature_kind in ("text", "thought"):
                        pass
                    else:
                        message_signature = sig
                        message_signature_kind = ordinary_kind

            if not message_payload.get("tool_calls") and openai_finish_reason == "tool_calls":
                openai_finish_reason = "stop"
            if normal_content_str or not message_payload.get("tool_calls"):
                message_payload["content"] = normal_content_str
            else:
                message_payload["content"] = None
            if reasoning_str:
                message_payload["reasoning_content"] = reasoning_str

            if message_signature:
                message_payload["extra_content"] = thought_signature_extra(
                    message_signature, message_signature_kind)
                if (
                    allow_text_sig_cache
                    and not synthetic_tool_name
                    and not synthetic_hit
                    and not prefill_text
                    and openai_finish_reason == "stop"
                    and not message_payload.get("tool_calls")
                    and not has_inline_media
                    and "data:image/" not in clean_text_before_safety
                    and message_signature_kind in ("text", "signature_only")
                ):
                    text_signature_store.put(
                        request_model_str, clean_text_before_safety, message_signature, message_signature_kind
                    )
            if (
                is_image_response_model
                and img_lead_text_chunks
                and img_lead_text_sig
                and not prefill_text
                and openai_finish_reason == "stop"
            ):
                image_lead_text_signature_store.put(
                    request_model_str,
                    "".join(img_lead_text_chunks),
                    img_lead_text_sig,
                    image_data=first_resp_image_bytes,
                    alt_image_data=first_resp_image_opt_bytes,
                )
            if ordinary_metadata:
                google = message_payload.setdefault("extra_content", {}).setdefault("google", {})
                google["ordinary_parts"] = ordinary_metadata
            if message_payload.get("tool_calls") and order_descriptors:
                google = message_payload.setdefault("extra_content", {}).setdefault("google", {})
                google["part_order"] = order_descriptors

            choice_item = {"index": i, "message": message_payload, "finish_reason": openai_finish_reason}
            if hasattr(candidate, "logprobs") and candidate.logprobs is not None:
                choice_item["logprobs"] = candidate.logprobs
            choices.append(choice_item)

    elif hasattr(gemini_response_obj, "text") and gemini_response_obj.text is not None:
        content_str = gemini_response_obj.text or ""
        choices.append({"index": 0, "message": {"role": "assistant", "content": content_str}, "finish_reason": "stop"})
    else:
        choices.append({"index": 0, "message": {"role": "assistant", "content": None}, "finish_reason": "stop"})

    usage_data: Dict[str, Any] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    if hasattr(gemini_response_obj, "usage_metadata") and gemini_response_obj.usage_metadata is not None:
        um = gemini_response_obj.usage_metadata
        p_tk = int(getattr(um, "prompt_token_count", 0) or 0)
        out_tk = int(getattr(um, "candidates_token_count", 0) or 0)
        raw_th = getattr(um, "thoughts_token_count", None)
        if raw_th is None:
            raw_th = getattr(um, "thought_token_count", None)
        tool_p_tk = int(getattr(um, "tool_use_prompt_token_count", 0) or 0)
        raw_tot = getattr(um, "total_token_count", None)
        if raw_tot is None and isinstance(getattr(um, "model_extra", None), dict):
            raw_tot = um.model_extra.get("totalTokenCount") or um.model_extra.get("total_token_count")
        if raw_th is None and isinstance(getattr(um, "model_extra", None), dict):
            raw_th = um.model_extra.get("thoughtsTokenCount") or um.model_extra.get("thoughts_token_count")
        th_tk = int(raw_th or 0) if raw_th is not None else 0
        if raw_tot and int(raw_tot) > (p_tk + out_tk + tool_p_tk + th_tk):
            residual_gen = int(raw_tot) - p_tk - tool_p_tk
            th_tk = max(th_tk, residual_gen - out_tk)
        comp_tk = out_tk + th_tk
        init_p_raw = getattr(um, "initial_prompt_token_count", None)
        init_p_tk = int(init_p_raw) if isinstance(init_p_raw, int) and init_p_raw > 0 else 0
        if 0 < init_p_tk < p_tk:
            # Long Decode 分段续写场景：向下游返回真实上下文长度，避免客户端误判上下文翻倍提前压缩
            display_p_tk = init_p_tk
            tot_tk = display_p_tk + comp_tk
        else:
            display_p_tk = p_tk
            tot_tk = int(raw_tot) if raw_tot else (p_tk + comp_tk)
        usage_data["prompt_tokens"] = display_p_tk
        usage_data["completion_tokens"] = comp_tk
        usage_data["total_tokens"] = tot_tk
        if th_tk > 0:
            usage_data["completion_tokens_details"] = {"reasoning_tokens": th_tk}

    return {
        "id": base_id, "object": "chat.completion", "created": response_timestamp,
        "model": request_model_str, "choices": choices,
        "usage": usage_data
    }


def convert_to_openai_format(
    gemini_response: Any,
    model: str,
    synthetic_tool_name: str = "",
    prefill_text: str = "",
    *,
    allow_text_sig_cache: bool = True,
) -> Dict[str, Any]:
    return process_gemini_response_to_openai_dict(
        gemini_response,
        model,
        synthetic_tool_name=synthetic_tool_name,
        prefill_text=prefill_text,
        allow_text_sig_cache=allow_text_sig_cache,
    )
