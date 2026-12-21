"""
Studio (Cookie) 通道 Token 用量映射与 batchGraphql CountTokens 官方精确计数模块。
"""

import json
import asyncio
import httpx
from typing import Any, Optional, Dict

from runtime_state import app_state
from logger import stats
from cookie_auth import (
    build_headers,
    BATCH_GRAPHQL_URL,
    COUNT_TOKENS_QUERY_SIGNATURE,
    COUNT_TOKENS_OPERATION_NAME,
)
from upstreams.cookie_protocol import (
    _is_project_error,
    _is_cookie_expired_error,
    _extract_clean_error_message,
    _is_retryable_error,
    _build_request_context,
    _is_thought_part,
    _get_cookie_string,
)

# ========== token 用量映射 ==========

def _extract_studio_usage_detail(usage_meta: dict | None) -> tuple[int, int, int, int]:
    """提取 Studio(Cookie) 通道返回的 (输入Tokens, 思考Tokens, 正文Tokens, 总Tokens)。"""
    usage_meta = usage_meta or {}
    p = int(usage_meta.get("promptTokenCount", 0) or 0)
    out_c = int(usage_meta.get("candidatesTokenCount", 0) or 0)
    raw_th = usage_meta.get("thoughtsTokenCount")
    tool_p = int(usage_meta.get("toolUsePromptTokenCount", 0) or 0)
    raw_tot = int(usage_meta.get("totalTokenCount", 0) or 0)
    if raw_th is not None:
        th = int(raw_th or 0)
    elif raw_tot > (p + out_c + tool_p):
        th = raw_tot - p - out_c - tool_p
    else:
        th = 0
    comp = out_c + th
    t = raw_tot or (p + comp)
    return p, th, out_c, t


def _extract_studio_cached_tokens(usage_meta: dict | None, prompt_tokens: int = 0) -> int:
    """提取 Studio(Cookie) 通道隐式前缀缓存命中 Token 数（cachedContentTokenCount）。"""
    usage_meta = usage_meta or {}
    raw = usage_meta.get("cachedContentTokenCount")
    if raw is None:
        raw = usage_meta.get("cached_content_token_count")
    try:
        c = max(0, int(raw or 0))
    except (TypeError, ValueError):
        c = 0
    if prompt_tokens > 0 and c > prompt_tokens:
        c = prompt_tokens
    return c


def _map_usage(usage_meta: dict | None) -> dict:
    p, th, out_c, t = _extract_studio_usage_detail(usage_meta)
    cached = _extract_studio_cached_tokens(usage_meta, p)
    comp = out_c + th
    res: dict = {"prompt_tokens": p, "completion_tokens": comp, "total_tokens": t}
    if cached > 0:
        res["prompt_tokens_details"] = {"cached_tokens": cached}
    if th > 0:
        res["completion_tokens_details"] = {"reasoning_tokens": th}
    return res


def _record_studio_usage(usage_meta: dict | None) -> dict:
    """将 Studio(Cookie) 通道返回的 usageMetadata 计入全局算力统计（无 token 时仅计成功次数）。"""
    p_tk, th_tk, out_tk, t_tk = _extract_studio_usage_detail(usage_meta)
    cached_tk = _extract_studio_cached_tokens(usage_meta, p_tk)
    comp_tk = th_tk + out_tk
    if p_tk > 0 or comp_tk > 0:
        stats.add_tokens(p_tk, comp_tk, cached_tokens=cached_tk)
        _c_note = f" (缓存命中: {cached_tk})" if cached_tk > 0 else ""
        print(f"💰 [Studio 算力统计] 输入: {p_tk}{_c_note} | 思考: {th_tk} | 正文: {out_tk} | 总计: {t_tk} Tokens")
    else:
        stats.add_success()
    return _map_usage(usage_meta)


# ========== CountTokens 官方精确 Token 统计 ==========

COUNT_TOKENS_TIMEOUT = httpx.Timeout(connect=10.0, read=10.0, write=10.0, pool=5.0)
COUNT_TOKENS_AWAIT_SECONDS = 12.0
_COUNT_TOKENS_SIG_WARNED = False


def _swallow_task_exc(task: asyncio.Task) -> None:
    if task.cancelled():
        return
    try:
        task.exception()
    except Exception:
        pass


def _cancel_task_quietly(task: Optional[asyncio.Task]) -> None:
    if task is not None and not task.done():
        task.cancel()


def _sanitize_count_part(part: Any, *, text_only: bool = False) -> Optional[dict]:
    if not isinstance(part, dict):
        return None
    if not text_only:
        clean: Dict[str, Any] = {}
        txt = part.get("text")
        if txt is not None:
            txt_s = str(txt)
            if txt_s:
                clean["text"] = txt_s
                if _is_thought_part(part):
                    clean["thought"] = True
        for k in ("inlineData", "fileData", "functionCall", "functionResponse"):
            if part.get(k):
                clean[k] = part[k]
        return clean or None

    txt = part.get("text")
    if txt is not None and str(txt):
        c: Dict[str, Any] = {"text": str(txt)}
        if _is_thought_part(part):
            c["thought"] = True
        return c
    for k in ("functionCall", "functionResponse"):
        if isinstance(part.get(k), dict):
            try:
                return {"text": json.dumps(part[k], ensure_ascii=False, separators=(",", ":"))}
            except Exception:
                return None
    return None


def _prepare_count_tokens_contents(
    variables: Optional[dict],
    *,
    text_only: bool = False,
) -> list[dict]:
    """从 StreamGenerateContent 的 variables 提取可供 CountTokens 计数的标准 contents 列表。"""
    if not isinstance(variables, dict):
        return []
    out: list[dict] = []

    sys_inst = variables.get("systemInstruction")
    if isinstance(sys_inst, dict):
        sys_parts = []
        for p in (sys_inst.get("parts") or []):
            cp = _sanitize_count_part(p, text_only=text_only)
            if cp:
                sys_parts.append(cp)
        if sys_parts:
            out.append({"role": "user", "parts": sys_parts})

    tools = variables.get("tools")
    if isinstance(tools, list):
        decls = []
        for t in tools:
            if isinstance(t, dict) and isinstance(t.get("functionDeclarations"), list):
                decls.extend(t["functionDeclarations"])
        if decls:
            try:
                decls_txt = json.dumps(decls, ensure_ascii=False, separators=(",", ":"))
                if decls_txt:
                    out.append({"role": "user", "parts": [{"text": decls_txt}]})
            except Exception:
                pass

    for item in (variables.get("contents") or []):
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user")
        clean_parts = []
        for p in (item.get("parts") or []):
            cp = _sanitize_count_part(p, text_only=text_only)
            if cp:
                clean_parts.append(cp)
        if clean_parts:
            out.append({"role": role, "parts": clean_parts})
    return out


def _build_count_tokens_body(
    project_id: str,
    model_name: str,
    contents: list[dict],
) -> dict:
    model_path = f"projects/{project_id}/locations/global/publishers/google/models/{model_name}"
    return {
        "requestContext": _build_request_context(project_id),
        "querySignature": COUNT_TOKENS_QUERY_SIGNATURE,
        "operationName": COUNT_TOKENS_OPERATION_NAME,
        "variables": {
            "contents": contents,
            "endpoint": model_path,
            "model": "",
        },
    }


def _parse_json_items_sync(payload_text: str) -> list[dict]:
    text = (payload_text or "").strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [x for x in parsed if isinstance(x, dict)]
        if isinstance(parsed, dict):
            return [parsed]
        return []
    except json.JSONDecodeError:
        pass

    out: list[dict] = []
    pos = 0
    n = len(text)
    while pos < n:
        start = text.find("{", pos)
        if start == -1:
            break
        depth = 0
        in_str = False
        esc = False
        end = -1
        for i in range(start, n):
            ch = text[i]
            if esc:
                esc = False
                continue
            if ch == "\\":
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
        if end == -1:
            break
        try:
            obj = json.loads(text[start:end + 1])
            if isinstance(obj, dict):
                out.append(obj)
        except json.JSONDecodeError:
            pass
        pos = end + 1
    return out


def _extract_count_tokens_total(payload_text: str) -> tuple[Optional[int], Optional[str]]:
    """从 batchGraphql CountTokens 响应中提取 totalTokens（兼容 ui.countTokensV2 及回退路径）。"""
    items = _parse_json_items_sync(payload_text)
    errs: list[str] = []
    for item in items:
        if isinstance(item.get("error"), dict):
            errs.append(_extract_clean_error_message(item["error"]))
        if isinstance(item.get("errors"), list):
            for e in item["errors"]:
                errs.append(_extract_clean_error_message(e))
        for res in (item.get("results") or []):
            if not isinstance(res, dict):
                continue
            if isinstance(res.get("errors"), list):
                for e in res["errors"]:
                    errs.append(_extract_clean_error_message(e))
            data = res.get("data")
            if not isinstance(data, dict):
                continue
            ui = data.get("ui") if isinstance(data.get("ui"), dict) else {}
            candidates = (
                ui.get("countTokensV2"),
                ui.get("countTokens"),
                data.get("countTokensV2"),
                data.get("countTokens"),
                data,
            )
            for node in candidates:
                if not isinstance(node, dict):
                    continue
                for k in ("totalTokens", "total_tokens"):
                    val = node.get(k)
                    if val is not None:
                        try:
                            return max(0, int(val)), None
                        except (TypeError, ValueError):
                            pass
                details = node.get("promptTokensDetails") or node.get("prompt_tokens_details")
                if isinstance(details, list) and details:
                    det_sum = 0
                    found_any = False
                    for d_item in details:
                        if isinstance(d_item, dict):
                            tc = d_item.get("tokenCount")
                            if tc is None:
                                tc = d_item.get("token_count")
                            if tc is not None:
                                try:
                                    det_sum += max(0, int(tc))
                                    found_any = True
                                except (TypeError, ValueError):
                                    pass
                    if found_any:
                        return det_sum, None
    return None, ("；".join(errs)[:600] if errs else None)


async def _count_tokens_via_graphql(
    client: httpx.AsyncClient,
    headers: dict,
    project_id: str,
    model_name: str,
    contents: list[dict],
    *,
    fallback_builder: Any = None,
) -> Optional[int]:
    """调用 batchGraphql CountTokens 获取官方精确 Token 数（失败静默降级返回 None，绝不影响正常对话）。"""
    global _COUNT_TOKENS_SIG_WARNED
    if not contents:
        return 0

    async def _post_once(c_list: list[dict]) -> tuple[Optional[int], Optional[str], int]:
        req_body = _build_count_tokens_body(project_id, model_name, c_list)
        resp = await client.post(
            BATCH_GRAPHQL_URL,
            headers=headers,
            json=req_body,
            timeout=COUNT_TOKENS_TIMEOUT,
        )
        if resp.status_code == 200:
            total, err_msg = _extract_count_tokens_total(resp.text)
            return total, err_msg, 200
        return None, _extract_clean_error_message(resp.text), resp.status_code

    try:
        total, err_msg, status = await _post_once(contents)
        if total is not None:
            return total

        low_err = (err_msg or "").lower()
        if "query_signature_not_found" in low_err:
            if not _COUNT_TOKENS_SIG_WARNED:
                _COUNT_TOKENS_SIG_WARNED = True
                print(
                    "⚠️ [Studio CountTokens] Google 已轮换 CountTokens 签名（QUERY_SIGNATURE_NOT_FOUND），"
                    "Cookie 通道 Token 统计暂时跳过，不影响正常对话。"
                )
            return None

        if (
            fallback_builder is not None
            and status in (200, 400)
            and not _is_cookie_expired_error(low_err)
            and not _is_project_error(low_err)
            and not _is_retryable_error(low_err)
        ):
            fb_contents = fallback_builder()
            if fb_contents and fb_contents != contents:
                fb_total, fb_err, fb_status = await _post_once(fb_contents)
                if fb_total is not None:
                    return fb_total
                err_msg, status = fb_err, fb_status

        if app_state.get_setting("debug_outbound", False):
            print(f"⚠️ [Studio CountTokens] 计数未成功（HTTP {status}）：{(err_msg or '无返回')[:300]}")
        return None
    except asyncio.CancelledError:
        raise
    except Exception as e:
        if app_state.get_setting("debug_outbound", False):
            print(f"⚠️ [Studio CountTokens] 计数请求异常（已静默跳过）：{type(e).__name__}: {e}")
        return None


def _start_prompt_count_task(
    client: httpx.AsyncClient,
    headers: dict,
    project_id: str,
    model_name: str,
    variables: Optional[dict],
) -> Optional[asyncio.Task]:
    """与 StreamGenerateContent 并发启动输入 Token 计数任务，实现几乎零额外延迟。"""
    prompt_contents = _prepare_count_tokens_contents(variables, text_only=False)
    if not prompt_contents:
        return None
    task = asyncio.create_task(
        _count_tokens_via_graphql(
            client,
            headers,
            project_id,
            model_name,
            prompt_contents,
            fallback_builder=lambda: _prepare_count_tokens_contents(variables, text_only=True),
        )
    )
    task.add_done_callback(_swallow_task_exc)
    return task


def _build_output_count_contents(
    raw_output_text: str = "",
    output_images: Optional[list[dict]] = None,
    output_tool_calls: Optional[list[dict]] = None,
    *,
    text_only: bool = False,
) -> list[dict]:
    parts: list[dict] = []
    if raw_output_text:
        parts.append({"text": raw_output_text})
    if not text_only:
        for im in (output_images or []):
            if isinstance(im, dict) and im.get("mimeType") and im.get("data"):
                parts.append({"inlineData": {"mimeType": im["mimeType"], "data": im["data"]}})
        for tc in (output_tool_calls or []):
            if isinstance(tc, dict) and tc.get("name"):
                args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
                parts.append({"functionCall": {"name": str(tc["name"]), "args": args}})
    else:
        for tc in (output_tool_calls or []):
            if isinstance(tc, dict) and tc.get("name"):
                try:
                    tc_txt = json.dumps(
                        {"name": str(tc["name"]), "args": tc.get("args") or {}},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    parts.append({"text": tc_txt})
                except Exception:
                    pass
    return [{"role": "model", "parts": parts}] if parts else []


async def _resolve_studio_usage_meta(
    usage_meta: Optional[dict],
    *,
    client: httpx.AsyncClient,
    headers: dict,
    project_id: str,
    model_name: str,
    prompt_task: Optional[asyncio.Task] = None,
    prompt_variables: Optional[dict] = None,
    raw_thought_text: str = "",
    raw_output_text: str = "",
    output_images: Optional[list[dict]] = None,
    output_tool_calls: Optional[list[dict]] = None,
) -> Optional[dict]:
    """若上游未回传 usageMetadata，自动通过 CountTokens 补齐精确的输入 / 思考 / 正文 Token 统计。"""
    if isinstance(usage_meta, dict) and usage_meta:
        p0, th0, out0, _ = _extract_studio_usage_detail(usage_meta)
        if p0 > 0 or th0 > 0 or out0 > 0:
            _cancel_task_quietly(prompt_task)
            return usage_meta

    fresh_headers = build_headers(_get_cookie_string()) or headers

    async def _bounded(aw: Any) -> Optional[int]:
        if aw is None:
            return 0
        try:
            res = await asyncio.wait_for(aw, timeout=COUNT_TOKENS_AWAIT_SECONDS)
            return res if isinstance(res, int) else None
        except asyncio.CancelledError:
            raise
        except Exception:
            return None

    if prompt_task is not None:
        prompt_aw: Any = prompt_task
    elif prompt_variables:
        p_contents = _prepare_count_tokens_contents(prompt_variables, text_only=False)
        prompt_aw = (
            _count_tokens_via_graphql(
                client,
                fresh_headers,
                project_id,
                model_name,
                p_contents,
                fallback_builder=lambda: _prepare_count_tokens_contents(prompt_variables, text_only=True),
            )
            if p_contents
            else None
        )
    else:
        prompt_aw = None

    thought_aw: Any = (
        _count_tokens_via_graphql(
            client,
            fresh_headers,
            project_id,
            model_name,
            [{"role": "model", "parts": [{"text": raw_thought_text, "thought": True}]}],
        )
        if (raw_thought_text and raw_thought_text.strip())
        else None
    )

    body_contents = _build_output_count_contents(
        raw_output_text, output_images, output_tool_calls, text_only=False
    )
    body_aw: Any = (
        _count_tokens_via_graphql(
            client,
            fresh_headers,
            project_id,
            model_name,
            body_contents,
            fallback_builder=lambda: _build_output_count_contents(
                raw_output_text, output_images, output_tool_calls, text_only=True
            ),
        )
        if body_contents
        else None
    )

    p_cnt, th_cnt, out_cnt = await asyncio.gather(
        _bounded(prompt_aw),
        _bounded(thought_aw),
        _bounded(body_aw),
    )

    p_val = max(0, int(p_cnt)) if isinstance(p_cnt, int) else 0
    th_val = max(0, int(th_cnt)) if isinstance(th_cnt, int) else 0
    out_val = max(0, int(out_cnt)) if isinstance(out_cnt, int) else 0
    if p_val > 0 or th_val > 0 or out_val > 0:
        return {
            "promptTokenCount": p_val,
            "thoughtsTokenCount": th_val,
            "candidatesTokenCount": out_val,
            "totalTokenCount": p_val + th_val + out_val,
        }
    return usage_meta
