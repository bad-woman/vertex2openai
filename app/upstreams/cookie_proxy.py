"""
batchGraphql 直连代理上游通道

基于 Agent Platform Studio Express Mode 的 batchGraphql 协议实现。
无需任何浏览器，直接通过 Cookie + SAPISIDHASH 鉴权调用 batchGraphql 端点。

支持真正的实时流式响应、长思考保活（防 60s 超时）、429 智能退避重试，
并在客户端断开连接时立即停止上游调用与重试。
"""

import re
import json
import time
import uuid
import base64
import hashlib
import asyncio
import httpx
from typing import Any, Optional, Dict, AsyncGenerator
from fastapi import Request
from fastapi.responses import StreamingResponse, JSONResponse

from models import OpenAIRequest, normalize_content_part
from upstreams.base import BaseUpstream
from runtime_state import app_state
import config as app_config
import model_capabilities as mc
from message_processing import (
    DEFAULT_IMAGE_PREFILL_NUDGE,
    _create_safety_ratings_html,
    apply_console_injection,
    apply_prefill_compat,
    select_prefill_template as _prefill_tpl,
    format_prefill_compat_log as _prefill_log,
    strip_prefill_overlap,
    PrefillDeduper,
    FunctionCallStreamAssembler,
    openai_content_to_wire_parts,
    sanitize_orphan_tool_turns,
    _coerce_tool_response,
    resolve_tool_call_signature,
    signature_from_extra,
    thought_signature_extra,
    ordinary_part_metadata,
    _requires_signature,
    _is_image_signature_model,
)
from logger import stats
from signature_store import (
    SignatureRecord,
    SignatureState,
    signature_store,
    image_signature_store,
    image_lead_text_signature_store,
    text_signature_store,
    SKIP_VALIDATOR_SENTINEL,
)
from schema_validation import validate_request_schemas
from synthetic_wrapper import (
    SyntheticSandboxSpec,
    build_emit_tool_declaration,
    create_sandbox_spec,
    extract_synthetic_content,
    is_builtin_search_tool,
    make_bad_woman_response_id,
    supports_stream_fc_args,
)

from cookie_auth import (
    build_headers,
    BATCH_GRAPHQL_URL,
    STREAM_GENERATE_QUERY_SIGNATURE,
    STREAM_GENERATE_OPERATION_NAME,
    COUNT_TOKENS_QUERY_SIGNATURE,
    COUNT_TOKENS_OPERATION_NAME,
)
from error_utils import (
    create_openai_error_response,
    redact_sensitive_text,
    sanitize_public_error_message,
    _DEBUG_OPAQUE_KEYS,
    _compact_debug_obj,
    _summ_obj,
    _RawSampler,
)

from upstreams.cookie_protocol import (
    RETRYABLE_KEYWORDS,
    COOKIE_EXPIRED_KEYWORDS,
    PROJECT_BILLING_KEYWORDS,
    PROJECT_ERROR_HINT,
    COOKIE_REFRESH_HINT,
    PREDICT_DENIED_HINT,
    _THINKING_RUNAWAY_HINT,
    _NO_BODY_HINT,
    _is_project_error,
    _is_predict_permission_denied,
    _is_cookie_expired_error,
    _get_auth_or_project_hint,
    _extract_clean_error_message,
    _diagnose_studio_error,
    _safety_html_if_enabled,
    _is_retryable_error,
    CookieAttemptError,
    _get_experiment_flags,
    _build_request_context,
    _build_thinking_config,
    _BUILTIN_SEARCH_NAMES,
    classify_tool_traffic,
    _SCHEMA_TYPES,
    _COOKIE_SCHEMA_SCALAR_KEYS,
    _resolve_local_schema_ref,
    _is_null_schema,
    _cookie_ui_schema,
    _tool_function,
    _normalized_tool_name,
    _is_builtin_search_name,
    _build_function_declarations,
    _build_tool_config,
    _stream_fc_args_error,
    _native_tool_error,
    _native_tool_error_response,
    _stable_cookie_tool_call_id,
    _signature_bytes_from_wire,
    _openai_tool_call,
    _plain_text_of,
    _encode_wire_signature,
    _parse_function_args,
    _ordinary_wire_parts_from_extra,
    _attach_message_signature,
    _is_standalone_wire_model_turn,
    _strip_midturn_wire_text_signatures,
    _convert_messages_to_contents,
    build_batch_graphql_body_async,
    _build_batch_graphql_body,
    _iter_json_objects,
    _FINISH_FILTERED,
    _map_finish_reason,
    _is_thought_part,
    _extract_from_results,
    _append_merged_ordinary_meta,
    _make_openai_chunk,
    _sse_heartbeat,
    _make_usage_chunk,
    _get_cookie_string,
    _get_project_id,
    _wants_usage,
)
from upstreams.cookie_usage import (
    _extract_studio_usage_detail,
    _extract_studio_cached_tokens,
    _map_usage,
    _record_studio_usage,
    COUNT_TOKENS_TIMEOUT,
    COUNT_TOKENS_AWAIT_SECONDS,
    _COUNT_TOKENS_SIG_WARNED,
    _swallow_task_exc,
    _cancel_task_quietly,
    _sanitize_count_part,
    _prepare_count_tokens_contents,
    _build_count_tokens_body,
    _parse_json_items_sync,
    _extract_count_tokens_total,
    _count_tokens_via_graphql,
    _start_prompt_count_task,
    _build_output_count_contents,
    _resolve_studio_usage_meta,
)

# ========== 单次流式请求执行器 ==========

async def _execute_stream_request_generator_once(
    client: httpx.AsyncClient,
    headers: dict,
    body: dict,
    sampler: "_RawSampler | None" = None,
) -> AsyncGenerator[tuple[str, Any], None]:
    has_content = False
    try:
        async with client.stream("POST", BATCH_GRAPHQL_URL, headers=headers, json=body) as response:

            if response.status_code != 200:
                error_text = await response.aread()
                raw_msg = error_text.decode('utf-8', errors='replace')
                clean_msg = _extract_clean_error_message(raw_msg)
                diag = _diagnose_studio_error(clean_msg, response.status_code)
                formatted_err = f"HTTP {response.status_code}（{diag}）：{clean_msg}"

                if (
                    response.status_code in (401, 403)
                    or _is_cookie_expired_error(clean_msg)
                    or _is_project_error(clean_msg)
                ):
                    hint = _get_auth_or_project_hint(clean_msg, response.status_code)
                    yield "cookie_error", formatted_err + hint
                    return

                if _stream_fc_args_error(clean_msg):
                    yield "stream_fc_args_unsupported", formatted_err
                    return
                if _native_tool_error(clean_msg):
                    yield "native_tool_unsupported", formatted_err
                    return
                is_retryable = response.status_code in (429, 500, 502, 503, 504) or _is_retryable_error(clean_msg)
                yield "retryable_error" if is_retryable else "fatal_error", formatted_err
                return

            async for obj in _iter_json_objects(response):
                if sampler is not None:
                    sampler.add(obj)
                for event_type, data in _extract_from_results(obj):
                    if event_type in ("text", "thought", "image", "function_call", "thought_signature"):
                        has_content = True
                        yield event_type, data

                    elif event_type in ("finish", "usage", "blocked", "safety"):
                        yield event_type, data

                    elif event_type == "error":
                        clean_msg = _extract_clean_error_message(data)
                        diag = _diagnose_studio_error(clean_msg, 200)
                        formatted_err = f"{diag} — {clean_msg}"

                        if _stream_fc_args_error(clean_msg) and not has_content:
                            yield "stream_fc_args_unsupported", formatted_err
                            return
                        if _native_tool_error(clean_msg) and not has_content:
                            yield "native_tool_unsupported", formatted_err
                            return
                        if (_is_cookie_expired_error(clean_msg) or _is_project_error(clean_msg)) and not has_content:
                            hint = _get_auth_or_project_hint(clean_msg, 200)
                            yield "cookie_error", formatted_err + hint
                            return
                        if _is_retryable_error(clean_msg) and not has_content:
                            yield "retryable_error", formatted_err
                            return
                        if not has_content:
                            yield "fatal_error", formatted_err
                            return

                        yield "api_error_text", formatted_err

    except Exception as e:
        err_msg = f"{type(e).__name__}: {e}"
        is_retryable = (
            isinstance(e, (httpx.TransportError, httpx.TimeoutException, TimeoutError, ConnectionError))
            or _is_retryable_error(err_msg)
            or "timeout" in err_msg.lower()
        )
        if not has_content:
            yield "retryable_error" if is_retryable else "fatal_error", err_msg
        else:
            yield "api_error_text", f"连接中断 ({err_msg})"


def _strip_stream_fc_args_in_graphql_body(body: dict) -> Optional[dict]:
    """剥离 batchGraphql 请求体中的 streamFunctionCallArguments（供模型或接口不支持分片参数时无损保留 compose_reply 重试）。"""
    if not isinstance(body, dict):
        return None
    vars_dict = body.get("variables")
    if not isinstance(vars_dict, dict):
        return None
    tc = vars_dict.get("toolConfig")
    if not isinstance(tc, dict):
        return None
    fcc = tc.get("functionCallingConfig")
    if not isinstance(fcc, dict) or "streamFunctionCallArguments" not in fcc:
        return None
    new_fcc = {k: v for k, v in fcc.items() if k != "streamFunctionCallArguments"}
    new_tc = dict(tc)
    new_tc["functionCallingConfig"] = new_fcc
    new_vars = dict(vars_dict)
    new_vars["toolConfig"] = new_tc
    new_body = dict(body)
    new_body["variables"] = new_vars
    return new_body


async def _execute_stream_request_generator(
    client: httpx.AsyncClient,
    headers: dict,
    body: dict,
    sampler: "_RawSampler | None" = None,
    fallback_body: Any = None,
    fallback_state: Optional[dict] = None,
) -> AsyncGenerator[tuple[str, Any], None]:
    active_body = body
    for _step in range(3):
        retry_mode = None
        last_err_data = None
        async for status, data in _execute_stream_request_generator_once(client, headers, active_body, sampler):
            if status == "stream_fc_args_unsupported":
                stripped = _strip_stream_fc_args_in_graphql_body(active_body)
                if stripped is not None:
                    print("⚠️ [Studio 抗截断兼容] 上游不支持 streamFunctionCallArguments，已自动剥离分片参数标志并保持 compose_reply 重试。")
                    active_body = stripped
                    retry_mode = "stripped_sfc"
                    break
                status = "native_tool_unsupported"
            if status == "native_tool_unsupported":
                last_err_data = data
                retry_mode = "fallback_no_tools"
                break
            yield status, data

        if retry_mode == "stripped_sfc":
            continue
        if retry_mode == "fallback_no_tools":
            if fallback_body is None:
                yield "fatal_error", last_err_data
                return
            if fallback_state is not None:
                fallback_state["latched"] = True
            resolved_fallback = fallback_body() if callable(fallback_body) else fallback_body
            if hasattr(resolved_fallback, "__await__"):
                resolved_fallback = await resolved_fallback
            print("⚠️ [Studio] 当前模型/协议拒绝原生函数 Schema；本次及后续重试固定降级为文本工具观测。")
            async for fallback_status, fallback_data in _execute_stream_request_generator_once(
                client, headers, resolved_fallback, sampler
            ):
                yield fallback_status, fallback_data
            return
        return


async def _collect_full_response_once(
    project_id, base_model_name, request_obj, headers, client_kwargs,
    fastapi_request, prefill_active: bool = False,
    force_search: bool = False, strip_thoughts: bool = False,
    sandbox_spec: Optional[SyntheticSandboxSpec] = None,
    fallback_body: Any = None,
) -> dict:
    """流式取回 batchGraphql 完整响应（供假流式与生图使用）：
    采用 client.stream 边收边喂给 FunctionCallStreamAssembler，遇到闭合死循环时毫秒级主动断流止损，
    且即便撞上 max_output_tokens 未闭合外层 JSON，也能完整保住已流式接收的全部正文。
    """
    if await fastapi_request.is_disconnected():
        return {"kind": "cancelled", "message": "客户端已断开连接。"}
    try:
        async def _collect_full_response_once_impl() -> dict:
            if await fastapi_request.is_disconnected():
                return {"kind": "cancelled", "message": "客户端已断开连接。"}
            body = await build_batch_graphql_body_async(
                project_id, base_model_name, request_obj,
                prefill_active=prefill_active, force_search=force_search,
                sandbox_spec=sandbox_spec, enable_stream_fc_args=False,
            )
            req_headers = build_headers(_get_cookie_string()) or headers
            fb_latched = False
            post_t0 = time.monotonic()
            async with httpx.AsyncClient(**client_kwargs) as client:
                active_vars = body.get("variables")
                prompt_count_task = _start_prompt_count_task(
                    client, req_headers, project_id, base_model_name, active_vars
                )
                try:
                    response = await client.post(BATCH_GRAPHQL_URL, headers=req_headers, json=body)
                    if (sandbox_spec and sandbox_spec.enabled or fallback_body is not None) and _native_tool_error_response(
                        response.status_code, response.text
                    ) and fallback_body is not None:
                        fb_latched = True
                        resolved_fb = fallback_body() if callable(fallback_body) else fallback_body
                        if hasattr(resolved_fb, "__await__"):
                            resolved_fb = await resolved_fb
                        print("⚠️ [Studio] 当前模型/协议拒绝原生函数 Schema；已自动剥离控制指令并降级为纯文本观测。")
                        _cancel_task_quietly(prompt_count_task)
                        active_vars = resolved_fb.get("variables") if isinstance(resolved_fb, dict) else active_vars
                        prompt_count_task = _start_prompt_count_task(
                            client, req_headers, project_id, base_model_name, active_vars
                        )
                        post_t0 = time.monotonic()
                        response = await client.post(BATCH_GRAPHQL_URL, headers=req_headers, json=resolved_fb)
                    post_elapsed = max(0.0, time.monotonic() - post_t0)

                    if response.status_code != 200:
                        clean_msg = _extract_clean_error_message(response.text)
                        diag = _diagnose_studio_error(clean_msg, response.status_code)
                        is_auth = (
                            response.status_code in (401, 403)
                            or _is_cookie_expired_error(clean_msg)
                            or _is_project_error(clean_msg)
                        )
                        hint = _get_auth_or_project_hint(clean_msg, response.status_code) if is_auth else ""
                        is_ret = (not is_auth) and (
                            response.status_code in (429, 500, 502, 503, 504) or _is_retryable_error(clean_msg)
                        )
                        return {
                            "kind": "cookie_error" if is_auth else ("retryable_error" if is_ret else "fatal_error"),
                            "status_code": response.status_code,
                            "message": f"HTTP {response.status_code}（{diag}）：{clean_msg}{hint}",
                        }

                    full_text, raw_text_only, reasoning_text, retry_error, fatal_error, auth_error, usage_meta = "", "", "", None, None, None, None
                    finish_raw, blocked_msg = None, None
                    safety_html = ""
                    sampler = _RawSampler()
                    synth_tool_name = (
                        sandbox_spec.emit_tool_name
                        if (sandbox_spec and sandbox_spec.enabled and not fb_latched)
                        else ""
                    )
                    synth_prefill = sandbox_spec.prefill_text if sandbox_spec else ""
                    fc_assembler = FunctionCallStreamAssembler(
                        synthetic_tool_name=synth_tool_name, prefill_text=synth_prefill
                    )
                    synth_text = ""

                    class _F:
                        def __init__(self, t):
                            self._t = t
                        async def aiter_text(self):
                            yield self._t

                    pending_img_bytes: list[bytes] = []
                    output_images: list[dict] = []
                    last_text_sig: Optional[bytes] = None
                    last_text_sig_kind: str = ""
                    is_img_sig_model_fake = _is_image_signature_model(base_model_name)
                    fake_img_lead_chunks: list[str] = []
                    fake_img_lead_sig: Optional[bytes] = None
                    fake_seen_img = False
                    fake_first_img_b: Optional[bytes] = None
                    async for obj in _iter_json_objects(_F(response.text)):
                        sampler.add(obj)
                        for et, data in _extract_from_results(obj):
                            if et == "text":
                                if fc_assembler.synthetic_hit:
                                    continue
                                full_text += data
                                raw_text_only += data
                                if is_img_sig_model_fake and not fake_seen_img and data:
                                    fake_img_lead_chunks.append(data)
                            elif et == "thought":
                                reasoning_text += data
                            elif et == "image":
                                img_md = data["markdown"] if isinstance(data, dict) else str(data)
                                img_b = data.get("raw_bytes", b"") if isinstance(data, dict) else b""
                                is_th_img = bool(data.get("is_thought")) if isinstance(data, dict) else False
                                if is_th_img:
                                    reasoning_text += img_md
                                else:
                                    fake_seen_img = True
                                    if img_b:
                                        pending_img_bytes.append(img_b)
                                        if fake_first_img_b is None:
                                            fake_first_img_b = img_b
                                    if isinstance(data, dict) and data.get("mime_type") and data.get("b64"):
                                        output_images.append({"mimeType": data["mime_type"], "data": data["b64"]})
                                    full_text += img_md
                            elif et == "thought_signature":
                                sig_b = _signature_bytes_from_wire(data.get("value"))
                                if sig_b:
                                    fc_assembler.note_turn_signature(sig_b)
                                    pk = data.get("part_kind") or ""
                                    if pk in ("text", "signature_only"):
                                        last_text_sig = sig_b
                                        last_text_sig_kind = pk
                                        if is_img_sig_model_fake and not fake_seen_img and fake_img_lead_sig is None:
                                            fake_img_lead_sig = sig_b
                                if sig_b and pending_img_bytes:
                                    for ib in pending_img_bytes:
                                        if not image_signature_store.get(ib):
                                            image_signature_store.put(ib, sig_b)
                            elif et == "function_call":
                                _, s_delta, _ = fc_assembler.feed_with_synthetic(
                                    data, thought_signature=_signature_bytes_from_wire(data.get("thought_signature")),
                                )
                                if s_delta:
                                    synth_text += s_delta
                            elif et == "finish":
                                finish_raw = data
                            elif et == "safety":
                                safety_html = _safety_html_if_enabled(data)
                            elif et == "blocked":
                                blocked_msg = data
                            elif et == "usage":
                                usage_meta = data
                            elif et == "error":
                                clean_em = _extract_clean_error_message(data)
                                diag = _diagnose_studio_error(clean_em, 200)
                                if (_is_cookie_expired_error(clean_em) or _is_project_error(clean_em)) and not full_text.strip() and not synth_text.strip():
                                    hint = _get_auth_or_project_hint(clean_em, 200)
                                    auth_error = f"{diag} — {clean_em}{hint}"
                                    break
                                if _is_retryable_error(clean_em) and not full_text.strip() and not synth_text.strip():
                                    retry_error = f"{diag} — {clean_em}"
                                    break
                                fatal_error = f"{diag} — {clean_em}"

                    tail_text = fc_assembler.flush_synthetic_tail()
                    if tail_text:
                        synth_text += tail_text
                    synth_extra_halted: list[str] = []
                    for c_item in fc_assembler.flush():
                        if synth_tool_name and c_item.get("name") == synth_tool_name:
                            synth_text += extract_synthetic_content(
                                c_item.get("args"),
                                emit_tool_name=synth_tool_name,
                                prefill_text=synth_prefill,
                                halted_out=synth_extra_halted,
                            )
                    if synth_text or fc_assembler.synthetic_hit:
                        full_text = synth_text

                    has_valid_body = bool(full_text.strip() or (synth_prefill and full_text))
                    if auth_error and not has_valid_body:
                        return {"kind": "cookie_error", "status_code": 403, "message": auth_error}
                    if retry_error and not has_valid_body:
                        return {"kind": "retryable_error", "status_code": 503, "message": retry_error}
                    if fatal_error and not has_valid_body:
                        return {"kind": "fatal_error", "status_code": 400, "message": fatal_error}

                    if not has_valid_body:
                        detail = f"finishReason={finish_raw or '无'}"
                        if blocked_msg:
                            detail += f"；promptFeedback 拦截：{blocked_msg}"
                        print(f"🔎 [Studio 诊断] 模型={base_model_name} 假流式无正文（{detail}）。原始响应样本：\n{sampler.dump()}")
                        is_synth_retry = bool(synth_tool_name and not blocked_msg)
                        return {
                            "kind": "retryable_error" if is_synth_retry else "fatal_error",
                            "status_code": 400 if blocked_msg else 502,
                            "message": f"上游未返回图片或正文（{detail}，{'将自动重试' if is_synth_retry else '不可重试'}）。已在运行日志记录原始响应样本。",
                        }

                    raw_out_for_count = synth_text if (synth_text or fc_assembler.synthetic_hit) else raw_text_only
                    usage_meta = await _resolve_studio_usage_meta(
                        usage_meta,
                        client=client,
                        headers=req_headers,
                        project_id=project_id,
                        model_name=base_model_name,
                        prompt_task=prompt_count_task,
                        prompt_variables=active_vars,
                        raw_thought_text=reasoning_text,
                        raw_output_text=raw_out_for_count,
                        output_images=output_images,
                    )

                    if fatal_error:
                        pub_fatal_fake = sanitize_public_error_message(502, str(fatal_error))
                        full_text += f"\n\n[请求中断] {pub_fatal_fake}"

                    _fake_fin_r = "stop" if (fc_assembler.synthetic_halted or bool(synth_extra_halted)) else _map_finish_reason(finish_raw)
                    _is_synth_active = bool(sandbox_spec and sandbox_spec.enabled)
                    if (
                        not _is_synth_active
                        and not fc_assembler.synthetic_hit
                        and not prefill_active
                        and not fatal_error
                        and _fake_fin_r == "stop"
                        and not pending_img_bytes
                        and last_text_sig
                        and last_text_sig_kind in ("text", "signature_only")
                        and "data:image/" not in full_text
                    ):
                        text_signature_store.put(base_model_name, full_text, last_text_sig, last_text_sig_kind)
                    if (
                        is_img_sig_model_fake
                        and fake_img_lead_chunks
                        and fake_img_lead_sig
                        and not prefill_active
                        and not fatal_error
                        and _fake_fin_r == "stop"
                    ):
                        image_lead_text_signature_store.put(
                            base_model_name,
                            "".join(fake_img_lead_chunks),
                            fake_img_lead_sig,
                            image_data=fake_first_img_b,
                        )
                    return {
                        "kind": "ok",
                        "full_text": full_text + safety_html,
                        "raw_body_len": len(full_text),
                        "unary_elapsed": post_elapsed,
                        "reasoning_text": "" if strip_thoughts else reasoning_text,
                        "finish_reason": _fake_fin_r,
                        "raw_finish_reason": str(finish_raw or ""),
                        "usage_meta": usage_meta,
                    }
                finally:
                    _cancel_task_quietly(prompt_count_task)

        return await _collect_full_response_once_impl()
    except asyncio.CancelledError:
        raise
    except Exception as e:
        em = f"{type(e).__name__}: {e}"
        is_ret = (
            isinstance(e, (httpx.TransportError, httpx.TimeoutException, TimeoutError, ConnectionError))
            or _is_retryable_error(em)
            or "timeout" in em.lower()
        )
        return {
            "kind": "retryable_error" if is_ret else "fatal_error",
            "status_code": 502 if is_ret else 500,
            "message": f"Studio 代理请求异常（{em}）",
        }


class CookieProxyUpstream(BaseUpstream):
    """batchGraphql 直连代理（支持与 Express API Key 跨通道互备轮询）。"""

    def check_cookie_ready(self) -> tuple[bool, str, str, Optional[dict], int, str]:
        """检查 Cookie 与 Project ID 是否已配置且包含 SAPISID。"""
        cookie_str = _get_cookie_string()
        if not cookie_str:
            return False, "", "", None, 401, (
                "未配置 Google Cookie。请在大盘「通道与凭证」页粘贴 Cookie 和 Project ID，"
                "或设置环境变量 GOOGLE_COOKIE 和 GOOGLE_PROJECT_ID。"
            )
        project_id = _get_project_id()
        if not project_id:
            return False, cookie_str, "", None, 400, (
                "未配置 Google Cloud Project ID。请在大盘「通道与凭证」页填写，"
                "或直接粘贴含 ?project=xxx 的控制台 URL 自动提取。"
            )
        headers = build_headers(cookie_str)
        if not headers:
            return False, cookie_str, project_id, None, 401, (
                "当前配置的 Cookie 中缺少 SAPISID / __Secure-3PAPISID 字段，无法计算 SAPISIDHASH 认证头。"
                "请确保从已登录的 console.cloud.google.com 复制完整 Request Cookie 头。"
            )
        return True, cookie_str, project_id, headers, 200, ""

    async def execute_once(
        self,
        orig_request_obj: OpenAIRequest,
        fastapi_request: Request,
        telemetry: Optional[dict] = None,
    ):
        """执行单次 Cookie 通道请求（失败抛出 CookieAttemptError 交由外层统一调度器决定重试或切换 Key）。"""
        validate_request_schemas(orig_request_obj)

        ready, cookie_str, project_id, headers, err_code, err_text = self.check_cookie_ready()
        if not ready:
            raise CookieAttemptError(err_code, err_text, is_retryable=False, is_auth_or_billing=True)

        request_obj = orig_request_obj.model_copy(deep=True)
        _tool_info = classify_tool_traffic(request_obj.messages, request_obj.tools)
        force_builtin_search = bool(_tool_info["builtin_search"])
        _choice_name = _normalized_tool_name(request_obj.tool_choice) if isinstance(request_obj.tool_choice, dict) else ""
        _forced_search = bool(
            _choice_name
            and _choice_name not in set(_tool_info["custom_names"])
            and _is_builtin_search_name(_choice_name)
        )
        native_custom_tools = bool(_tool_info["custom_names"] or _tool_info["history"])

        model_display = (request_obj.model or "").strip()
        base_model_name = model_display
        while True:
            _low_m = base_model_name.lower()
            if _low_m.endswith("-search"):
                base_model_name = base_model_name[:-len("-search")]
                continue
            _m_th = re.search(r"-think-(?:minimal|low|medium|high|xhigh|off|none)$", _low_m)
            if _m_th:
                base_model_name = base_model_name[:_m_th.start()]
                continue
            break

        _profile = mc.get_profile(base_model_name)
        prefill_text = ""
        prefill_active = False
        _inj_settings = app_state.get_effective_settings(base_model_name)
        _injected, _inj_notes = apply_console_injection(
            request_obj.messages,
            system_text=_inj_settings.get("inject_system_instruction", ""),
            prefill_text=_inj_settings.get("inject_prefill", ""),
            has_tools=bool(_tool_info["declared"] or _tool_info["history"]),
            is_image_model=_profile["is_image"],
            allow_image_prefill=bool(_inj_settings.get("inject_prefill_for_image", False)),
        )
        for _n in _inj_notes:
            print(_n)
        if _injected is not request_obj.messages:
            request_obj = request_obj.model_copy(update={"messages": _injected})

        orig_clean_msgs = request_obj.messages
        sandbox_spec = create_sandbox_spec(base_model_name, request_obj, _inj_settings)
        synth_tool_name = sandbox_spec.emit_tool_name if sandbox_spec.enabled else ""

        _prefill_mode = _inj_settings.get("prefill_mode", app_config.DEFAULT_SETTINGS["prefill_mode"])
        if _prefill_mode != "off" or synth_tool_name:
            _new_msgs, prefill_text, prefill_active = apply_prefill_compat(
                request_obj.messages,
                _prefill_mode,
                allow_model_last=not _profile["requires_user_last_turn"],
                instruction_template=_prefill_tpl(_inj_settings.get("prefill_instruction", ""), _profile["is_image"]),
                cot_guard=not _profile["is_image"],
                synthetic_tool_name=synth_tool_name,
                has_callable_client_tools=bool(sandbox_spec.real_tool_names),
            )
            if _new_msgs is not request_obj.messages:
                request_obj = request_obj.model_copy(update={"messages": _new_msgs})

        sandbox_spec.prefill_text = prefill_text or ""
        sandbox_spec.has_prefill = bool(prefill_active)

        client_kwargs = {
            "timeout": httpx.Timeout(connect=30.0, read=1800.0, write=30.0, pool=10.0),
            "follow_redirects": True,
        }
        if app_config.PROXY_URL:
            client_kwargs["proxy"] = app_config.PROXY_URL

        is_stream = request_obj.stream
        response_id = make_bad_woman_response_id(
            default_prefix="chatcmpl-studio",
            sandbox_enabled=sandbox_spec.enabled,
        )
        start_time = time.time()
        want_usage = _wants_usage(request_obj)
        debug_outbound = bool(app_state.get_setting("debug_outbound", False))

        _eff_settings = app_state.get_effective_settings(base_model_name)
        _tk = mc.resolve_thinking(
            request_obj.model or base_model_name, request_obj, _eff_settings,
            prefill_active=prefill_active,
        )
        strip_thoughts = bool(_tk.get("mode") and not _tk.get("include_thoughts", True))

        is_image = _profile["is_image"]
        fake_stream_enabled = bool(app_state.get_setting("fake_streaming", app_config.FAKE_STREAMING_ENABLED))
        if sandbox_spec.enabled and not is_image:
            _ck_mode_lbl = (
                "假流式"
                if (is_stream and fake_stream_enabled and not native_custom_tools)
                else ("流式·工具参数整包返回" if is_stream else "非流式")
            )
            print(
                f"🛡️ [抗截断] Studio(Cookie) 通道已启用工具传输 | 工具={sandbox_spec.emit_tool_name}"
                f" | 模式={_ck_mode_lbl}（Cookie私有协议无参数分片）"
            )
        _wants_search_flag = bool(
            (force_builtin_search or _forced_search or mc.has_search_suffix(model_display))
            and _profile.get("supports_search")
        )
        if telemetry is not None:
            telemetry["is_cookie"] = True
            telemetry["base_model"] = base_model_name
            telemetry["sandbox"] = bool(sandbox_spec.enabled and not is_image)
            telemetry["prefill"] = bool(prefill_active)
            telemetry["search"] = _wants_search_flag
            telemetry["thinking_resolved"] = _tk
            telemetry["include_thoughts"] = not strip_thoughts
            telemetry["is_image"] = bool(is_image)

        async def _build_clean_fallback_body(latch_dict: Optional[dict] = None) -> dict:
            """当模型/协议完全拒绝原生函数 Schema 降级为纯文本时，重新基于 orig_clean_msgs 构建请求体，
            彻底剥离 compose_reply 控制指令，防止模型在无工具状态下把正文裸写成 JSON 字符串。"""
            if latch_dict is not None:
                latch_dict["latched"] = True
            fb_req = request_obj
            if sandbox_spec.enabled and orig_clean_msgs is not None:
                fb_msgs = orig_clean_msgs
                if _prefill_mode != "off":
                    _clean_fb_msgs, _, _ = apply_prefill_compat(
                        orig_clean_msgs,
                        _prefill_mode,
                        allow_model_last=not _profile["requires_user_last_turn"],
                        instruction_template=_prefill_tpl(_inj_settings.get("prefill_instruction", ""), _profile["is_image"]),
                        cot_guard=not _profile["is_image"],
                        synthetic_tool_name="",
                        has_callable_client_tools=False,
                    )
                    fb_msgs = _clean_fb_msgs
                fb_req = request_obj.model_copy(update={"messages": fb_msgs})
            fb_body = await build_batch_graphql_body_async(
                project_id, base_model_name, fb_req,
                prefill_active=prefill_active, force_search=force_builtin_search,
                native_tools=False, sandbox_spec=None, enable_stream_fc_args=False,
            )
            if latch_dict is not None:
                latch_dict["variables"] = fb_body.get("variables")
            return fb_body

        # ---------- 1. 假流式（生图或开启假流式） ----------
        if is_stream and (is_image or (fake_stream_enabled and not native_custom_tools)):
            if telemetry is not None:
                telemetry["is_unary"] = True
                telemetry["mode_label"] = "🖼️ 生图假流" if is_image else "💓 假流式"
            async def studio_fake_stream_once():
                if await fastapi_request.is_disconnected():
                    if telemetry is not None:
                        telemetry["cancelled"] = True
                    return
                try:
                    hb_interval = float(app_state.get_setting(
                        "fake_streaming_interval", app_config.FAKE_STREAMING_INTERVAL_SECONDS) or 1.0)
                except (TypeError, ValueError):
                    hb_interval = 1.0
                hb_interval = max(0.5, hb_interval)

                fake_fb = (
                    (lambda: _build_clean_fallback_body())
                    if (native_custom_tools or sandbox_spec.enabled)
                    else None
                )
                collect_task = asyncio.create_task(
                    _collect_full_response_once(
                        project_id, base_model_name, request_obj, headers, client_kwargs,
                        fastapi_request, prefill_active=prefill_active,
                        force_search=force_builtin_search, strip_thoughts=strip_thoughts,
                        sandbox_spec=sandbox_spec, fallback_body=fake_fb,
                    )
                )
                try:
                    elapsed_hb = 0.0
                    while not collect_task.done():
                        await asyncio.sleep(0.5)
                        elapsed_hb += 0.5
                        if await fastapi_request.is_disconnected():
                            if telemetry is not None:
                                telemetry["cancelled"] = True
                            collect_task.cancel()
                            try:
                                await collect_task
                            except (asyncio.CancelledError, Exception):
                                pass
                            return
                        if not collect_task.done() and elapsed_hb >= hb_interval:
                            elapsed_hb = 0.0
                            keep_alive_data = {
                                "id": "chatcmpl-keepalive",
                                "object": "chat.completion.chunk",
                                "created": int(time.time()),
                                "model": model_display,
                                "choices": [{"delta": {"content": ""}, "index": 0, "finish_reason": None}],
                            }
                            yield f"data: {json.dumps(keep_alive_data, ensure_ascii=False)}\n\n"
                    res = await collect_task
                except asyncio.CancelledError:
                    if not collect_task.done():
                        collect_task.cancel()
                    raise

                kind = res.get("kind")
                if kind == "cancelled":
                    if telemetry is not None:
                        telemetry["cancelled"] = True
                    return
                if kind != "ok":
                    raise CookieAttemptError(
                        res.get("status_code", 500),
                        res.get("message", "生成失败"),
                        is_retryable=(kind == "retryable_error"),
                        is_auth_or_billing=(kind == "cookie_error"),
                    )

                yield _make_openai_chunk(response_id, model_display, role="assistant")
                full_text = res.get("full_text") or ""
                if prefill_text:
                    full_text = prefill_text + strip_prefill_overlap(prefill_text, full_text)
                if res.get("reasoning_text"):
                    yield _make_openai_chunk(response_id, model_display, reasoning_content=res["reasoning_text"])
                yield _make_openai_chunk(response_id, model_display, content=full_text or " ")
                p_u, th_u, out_u, _ = _extract_studio_usage_detail(res.get("usage_meta"))
                c_u = _extract_studio_cached_tokens(res.get("usage_meta"), p_u)
                usage = _record_studio_usage(res.get("usage_meta"))
                fin_r = res.get("finish_reason", "stop")
                if telemetry is not None:
                    telemetry["gen_time"] = float(res.get("unary_elapsed") or 0.0)
                    telemetry["finish_reason"] = fin_r
                    telemetry["raw_finish_reason"] = str(res.get("raw_finish_reason") or "")
                    telemetry["out_chars"] = len(full_text)
                    telemetry["has_usage"] = bool(p_u > 0 or th_u > 0 or out_u > 0)
                    telemetry["p_tk"] = p_u
                    telemetry["cached_tk"] = c_u
                    telemetry["th_tk"] = th_u
                    telemetry["out_tk"] = out_u
                if want_usage:
                    yield _make_usage_chunk(response_id, model_display, usage)
                yield _make_openai_chunk(response_id, model_display, finish_reason=fin_r)
                yield "data: [DONE]\n\n"
                print(f"✅ [Studio] {base_model_name} | 假流式完成")

            return StreamingResponse(studio_fake_stream_once(), media_type="text/event-stream")

        # ---------- 2. 真流式 ----------
        if is_stream:
            if telemetry is not None:
                telemetry["is_unary"] = False
                telemetry["mode_label"] = "⚡ 真流式"
            async def stream_generator_once():
                last_hb_ts = time.time()
                native_fallback_state = {"latched": False}

                if await fastapi_request.is_disconnected():
                    if telemetry is not None:
                        telemetry["cancelled"] = True
                    return

                body = await build_batch_graphql_body_async(
                    project_id, base_model_name, request_obj,
                    prefill_active=prefill_active, force_search=force_builtin_search,
                    native_tools=True, sandbox_spec=sandbox_spec, enable_stream_fc_args=False,
                )
                fallback_body = (
                    (lambda: _build_clean_fallback_body(native_fallback_state))
                    if (native_custom_tools or sandbox_spec.enabled)
                    else None
                )
                req_headers = build_headers(_get_cookie_string()) or headers
                if debug_outbound:
                    from api_helpers import print_outbound_debug_report
                    outbound_cfg = dict(body["variables"].get("generationConfig", {}))
                    if "tools" in body["variables"]:
                        outbound_cfg["tools"] = body["variables"]["tools"]
                    if "toolConfig" in body["variables"]:
                        outbound_cfg["toolConfig"] = body["variables"]["toolConfig"]
                    print_outbound_debug_report(
                        channel="Studio(Cookie)",
                        model_name=base_model_name,
                        gen_config_dict=outbound_cfg,
                        messages=request_obj.messages,
                        prefill_text=prefill_text,
                    )

                async with httpx.AsyncClient(**client_kwargs) as client:
                    has_yielded_to_client = False
                    prefill_emitted = not bool(prefill_text)
                    got_text = False
                    got_thought = False
                    got_tool_call = False
                    tool_call_index = 0
                    stream_ordinary_metadata = []
                    stream_part_order = []
                    usage_meta = None
                    finish_raw = None
                    blocked_msg = None
                    sampler = _RawSampler()
                    deduper = PrefillDeduper(prefill_text)
                    fc_assembler = FunctionCallStreamAssembler(
                        synthetic_tool_name=synth_tool_name, prefill_text=prefill_text
                    )
                    pending_stream_imgs: list[bytes] = []
                    raw_thought_chunks: list[str] = []
                    raw_text_chunks: list[str] = []
                    raw_synth_chunks: list[str] = []
                    stream_output_images: list[dict] = []
                    stream_output_tool_calls: list[dict] = []
                    first_stream_tool_id: Optional[str] = None
                    stream_req_t0 = time.monotonic()
                    first_tok_t0: Optional[float] = None
                    first_body_t0: Optional[float] = None
                    last_body_t0: Optional[float] = None
                    body_chunk_count = 0
                    first_body_chars = 0
                    stream_out_chars = len(prefill_text) if prefill_text else 0
                    saw_thought_stream = False
                    active_vars = body.get("variables")
                    fallback_prompt_restarted = False
                    prompt_count_task = _start_prompt_count_task(
                        client, req_headers, project_id, base_model_name, active_vars
                    )

                    stream_gen = _execute_stream_request_generator(
                        client, req_headers, body, sampler=sampler,
                        fallback_body=fallback_body, fallback_state=native_fallback_state,
                    )
                    try:
                        try:
                            async for status, data in stream_gen:
                                if not has_yielded_to_client and await fastapi_request.is_disconnected():
                                    if telemetry is not None:
                                        telemetry["cancelled"] = True
                                    return
                                if native_fallback_state["latched"]:
                                    if fc_assembler.synthetic_tool_name:
                                        fc_assembler.synthetic_tool_name = ""
                                        if telemetry is not None:
                                            telemetry["sandbox"] = False
                                    if not fallback_prompt_restarted and native_fallback_state.get("variables"):
                                        fallback_prompt_restarted = True
                                        _cancel_task_quietly(prompt_count_task)
                                        active_vars = native_fallback_state["variables"]
                                        prompt_count_task = _start_prompt_count_task(
                                            client, req_headers, project_id, base_model_name, active_vars
                                        )

                                if status == "thought":
                                    got_thought = True
                                    if isinstance(data, str) and data:
                                        raw_thought_chunks.append(data)
                                    if strip_thoughts:
                                        now_ts = time.time()
                                        if now_ts - last_hb_ts >= 2.0:
                                            last_hb_ts = now_ts
                                            yield _sse_heartbeat()
                                        continue
                                    if first_tok_t0 is None:
                                        first_tok_t0 = time.monotonic()
                                    saw_thought_stream = True

                                if status == "function_call":
                                    if first_tok_t0 is None:
                                        first_tok_t0 = time.monotonic()
                                    completed_calls, synth_delta, synth_sig = fc_assembler.feed_with_synthetic(
                                        data, thought_signature=_signature_bytes_from_wire(data.get("thought_signature")),
                                    )
                                    if synth_delta:
                                        raw_synth_chunks.append(synth_delta)
                                        if not has_yielded_to_client:
                                            print(f"⚡ [Studio] {base_model_name} | 连接建立，正在实时流式输出...")
                                            yield _make_openai_chunk(response_id, model_display, role="assistant")
                                            has_yielded_to_client = True
                                        if prefill_text and not prefill_emitted:
                                            prefill_emitted = True
                                            yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                                        got_text = True
                                        out = deduper.feed(synth_delta)
                                        if out:
                                            _ck_b_now = time.monotonic()
                                            if first_body_t0 is None:
                                                first_body_t0 = _ck_b_now
                                                first_body_chars = len(out)
                                            last_body_t0 = _ck_b_now
                                            body_chunk_count += 1
                                            stream_out_chars += len(out)
                                            _append_merged_ordinary_meta(
                                                stream_ordinary_metadata,
                                                stream_part_order,
                                                ordinary_part_metadata("text", out, synth_sig),
                                            )
                                            yield _make_openai_chunk(response_id, model_display, content=out)
                                    elif synth_sig and stream_ordinary_metadata:
                                        stream_ordinary_metadata[-1]["thought_signature"] = _encode_wire_signature(synth_sig)
                                    for c_item in completed_calls:
                                        if not has_yielded_to_client:
                                            print(f"⚡ [Studio] {base_model_name} | 连接建立，正在实时流式输出...")
                                            yield _make_openai_chunk(response_id, model_display, role="assistant")
                                            has_yielded_to_client = True
                                        stream_output_tool_calls.append({
                                            "name": c_item.get("name") or "",
                                            "args": c_item.get("args") or {},
                                        })
                                        tool_payload = _openai_tool_call(response_id, tool_call_index, c_item)
                                        tool_payload["index"] = tool_call_index
                                        if tool_call_index == 0:
                                            first_stream_tool_id = tool_payload["id"]
                                        stream_part_order.append({"type": "tool_call", "index": tool_call_index})
                                        yield _make_openai_chunk(response_id, model_display, tool_calls=[tool_payload])
                                        tool_call_index += 1
                                        got_tool_call = True
                                    if fc_assembler.synthetic_halted:
                                        _ck_h_reason = fc_assembler.synthetic_halt_reason or "闭合溢出"
                                        print(f"🛑 [Studio 抗截断保护] 检测到 {base_model_name} 触发熔断（{_ck_h_reason}），已平滑切除并立即断开上游流。")
                                        break

                                elif status == "thought_signature":
                                    signature = _signature_bytes_from_wire(data.get("value"))
                                    if signature:
                                        fc_assembler.note_turn_signature(signature)
                                        if first_stream_tool_id:
                                            rec_chk = signature_store.get_record(first_stream_tool_id)
                                            if rec_chk is None or rec_chk.state is not SignatureState.SIGNED:
                                                signature_store.put_record(
                                                    first_stream_tool_id, SignatureRecord(SignatureState.SIGNED, signature)
                                                )
                                    if signature and pending_stream_imgs:
                                        for ib in pending_stream_imgs:
                                            if not image_signature_store.get(ib):
                                                image_signature_store.put(ib, signature)
                                    if signature:
                                        p_kind = data.get("part_kind")
                                        can_attach_prev = (
                                            p_kind in ("text", "thought")
                                            and bool(stream_ordinary_metadata)
                                            and bool(stream_part_order)
                                            and stream_part_order[-1].get("type") == "ordinary"
                                            and stream_part_order[-1].get("index") == len(stream_ordinary_metadata) - 1
                                            and stream_ordinary_metadata[-1].get("kind") == p_kind
                                            and not stream_ordinary_metadata[-1].get("thought_signature")
                                        )
                                        if can_attach_prev:
                                            stream_ordinary_metadata[-1]["thought_signature"] = _encode_wire_signature(signature)
                                        else:
                                            _append_merged_ordinary_meta(
                                                stream_ordinary_metadata,
                                                stream_part_order,
                                                ordinary_part_metadata("signature_only", "", signature),
                                            )

                                elif status in ("text", "thought", "image", "api_error_text"):
                                    if status == "text" and fc_assembler.synthetic_hit:
                                        continue
                                    if status == "api_error_text" and not has_yielded_to_client:
                                        err_str = str(data)
                                        is_auth = _is_cookie_expired_error(err_str) or _is_project_error(err_str)
                                        is_ret = (not is_auth) and (
                                            _is_retryable_error(err_str) or err_str.startswith("连接中断")
                                        )
                                        raise CookieAttemptError(
                                            403 if is_auth else (503 if is_ret else 400),
                                            err_str,
                                            is_retryable=is_ret,
                                            is_auth_or_billing=is_auth,
                                        )
                                    if not has_yielded_to_client:
                                        print(f"⚡ [Studio] {base_model_name} | 连接建立，正在实时流式输出...")
                                        yield _make_openai_chunk(response_id, model_display, role="assistant")
                                        has_yielded_to_client = True

                                    if status == "thought":
                                        _append_merged_ordinary_meta(
                                            stream_ordinary_metadata,
                                            stream_part_order,
                                            ordinary_part_metadata("thought", data, None),
                                        )
                                        yield _make_openai_chunk(response_id, model_display, reasoning_content=data)
                                    elif status == "api_error_text":
                                        safe_admin = redact_sensitive_text(str(data), hide_projects=False)
                                        if telemetry is not None:
                                            telemetry["midstream_error"] = safe_admin
                                        print(f"❌ [Studio 流中断报错] 模型={base_model_name} | {safe_admin[:2000]}")
                                        pub_err = sanitize_public_error_message(502, str(data))
                                        yield _make_openai_chunk(response_id, model_display, content=f"\n\n[请求中断] {pub_err}")
                                    elif status == "image":
                                        if first_tok_t0 is None:
                                            first_tok_t0 = time.monotonic()
                                        img_md = data["markdown"] if isinstance(data, dict) else str(data)
                                        img_b = data.get("raw_bytes", b"") if isinstance(data, dict) else b""
                                        if img_b:
                                            pending_stream_imgs.append(img_b)
                                        if isinstance(data, dict) and data.get("mime_type") and data.get("b64"):
                                            stream_output_images.append({"mimeType": data["mime_type"], "data": data["b64"]})
                                        if prefill_text and not prefill_emitted:
                                            prefill_emitted = True
                                            yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                                        got_text = True
                                        _append_merged_ordinary_meta(
                                            stream_ordinary_metadata,
                                            stream_part_order,
                                            ordinary_part_metadata("text", img_md, None),
                                        )
                                        yield _make_openai_chunk(response_id, model_display, content=img_md)
                                    else:
                                        if first_tok_t0 is None:
                                            first_tok_t0 = time.monotonic()
                                        if isinstance(data, str) and data:
                                            raw_text_chunks.append(data)
                                        if prefill_text and not prefill_emitted:
                                            prefill_emitted = True
                                            yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                                        got_text = True
                                        out = deduper.feed(data)
                                        if out:
                                            _ck_t_now = time.monotonic()
                                            if first_body_t0 is None:
                                                first_body_t0 = _ck_t_now
                                                first_body_chars = len(out)
                                            last_body_t0 = _ck_t_now
                                            body_chunk_count += 1
                                            stream_out_chars += len(out)
                                            _append_merged_ordinary_meta(
                                                stream_ordinary_metadata,
                                                stream_part_order,
                                                ordinary_part_metadata("text", out, None),
                                            )
                                            yield _make_openai_chunk(response_id, model_display, content=out)

                                elif status == "finish":
                                    finish_raw = data
                                elif status == "safety":
                                    _sh = _safety_html_if_enabled(data)
                                    if _sh:
                                        yield _make_openai_chunk(response_id, model_display, content=_sh)
                                elif status == "usage":
                                    usage_meta = data
                                elif status == "blocked":
                                    blocked_msg = data

                                elif status == "cookie_error":
                                    if not has_yielded_to_client:
                                        raise CookieAttemptError(403, str(data), is_retryable=False, is_auth_or_billing=True)
                                    _salv_ck = fc_assembler.flush_synthetic_tail()
                                    if _salv_ck:
                                        _salv_out = deduper.feed(_salv_ck) if deduper else _salv_ck
                                        if _salv_out:
                                            yield _make_openai_chunk(response_id, model_display, content=_salv_out)
                                    if telemetry is not None:
                                        telemetry["midstream_error"] = redact_sensitive_text(str(data), hide_projects=False)
                                        telemetry["error_code"] = 403
                                    stats.add_error()
                                    pub_err = sanitize_public_error_message(403, str(data))
                                    yield _make_openai_chunk(response_id, model_display, content=f"\n\n[请求中断] {pub_err}")
                                    yield _make_openai_chunk(response_id, model_display, finish_reason="length")
                                    yield "data: [DONE]\n\n"
                                    return

                                elif status in ("retryable_error", "fatal_error"):
                                    if not has_yielded_to_client:
                                        raise CookieAttemptError(
                                            503 if status == "retryable_error" else 400,
                                            str(data),
                                            is_retryable=(status == "retryable_error"),
                                            is_auth_or_billing=False,
                                        )
                                    _salv_ck2 = fc_assembler.flush_synthetic_tail()
                                    if _salv_ck2:
                                        _salv_out2 = deduper.feed(_salv_ck2) if deduper else _salv_ck2
                                        if _salv_out2:
                                            yield _make_openai_chunk(response_id, model_display, content=_salv_out2)
                                    m_err_code = 503 if status == "retryable_error" else 400
                                    if telemetry is not None:
                                        telemetry["midstream_error"] = redact_sensitive_text(str(data), hide_projects=False)
                                        telemetry["error_code"] = m_err_code
                                    stats.add_error()
                                    pub_err = sanitize_public_error_message(m_err_code, str(data))
                                    yield _make_openai_chunk(response_id, model_display, content=f"\n\n[请求中断] {pub_err}")
                                    yield _make_openai_chunk(response_id, model_display, finish_reason="length")
                                    yield "data: [DONE]\n\n"
                                    return

                        finally:
                            if hasattr(stream_gen, "aclose"):
                                try:
                                    await stream_gen.aclose()
                                except Exception:
                                    pass

                        had_unclosed_synth = fc_assembler.has_unclosed_synthetic()
                        rem_synth = fc_assembler.flush_synthetic_tail()
                        rem_sig = fc_assembler.pop_synth_signature()
                        if rem_synth or rem_sig:
                            if rem_synth:
                                raw_synth_chunks.append(rem_synth)
                            out = deduper.feed(rem_synth) if (deduper and rem_synth) else rem_synth
                            if out:
                                stream_out_chars += len(out)
                                got_text = True
                                if not has_yielded_to_client:
                                    yield _make_openai_chunk(response_id, model_display, role="assistant")
                                    has_yielded_to_client = True
                                if prefill_text and not prefill_emitted:
                                    prefill_emitted = True
                                    yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                                _append_merged_ordinary_meta(
                                    stream_ordinary_metadata,
                                    stream_part_order,
                                    ordinary_part_metadata("text", out, rem_sig),
                                )
                                yield _make_openai_chunk(response_id, model_display, content=out)
                            elif rem_sig and stream_ordinary_metadata:
                                stream_ordinary_metadata[-1]["thought_signature"] = _encode_wire_signature(rem_sig)

                        for c_item in fc_assembler.flush():
                            if synth_tool_name and not native_fallback_state["latched"] and c_item.get("name") == synth_tool_name:
                                _extra_s = extract_synthetic_content(
                                    c_item.get("args"), emit_tool_name=synth_tool_name, prefill_text=prefill_text
                                )
                                if _extra_s:
                                    raw_synth_chunks.append(_extra_s)
                                _out_s = deduper.feed(_extra_s) if (deduper and _extra_s) else _extra_s
                                if _out_s:
                                    stream_out_chars += len(_out_s)
                                    got_text = True
                                    if not has_yielded_to_client:
                                        yield _make_openai_chunk(response_id, model_display, role="assistant")
                                        has_yielded_to_client = True
                                    if prefill_text and not prefill_emitted:
                                        prefill_emitted = True
                                        yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                                    _append_merged_ordinary_meta(
                                        stream_ordinary_metadata,
                                        stream_part_order,
                                        ordinary_part_metadata("text", _out_s, c_item.get("thought_signature")),
                                    )
                                    yield _make_openai_chunk(response_id, model_display, content=_out_s)
                                continue
                            if not has_yielded_to_client:
                                yield _make_openai_chunk(response_id, model_display, role="assistant")
                                has_yielded_to_client = True
                            stream_output_tool_calls.append({
                                "name": c_item.get("name") or "",
                                "args": c_item.get("args") or {},
                            })
                            tool_payload = _openai_tool_call(response_id, tool_call_index, c_item)
                            tool_payload["index"] = tool_call_index
                            if tool_call_index == 0:
                                first_stream_tool_id = tool_payload["id"]
                            stream_part_order.append({"type": "tool_call", "index": tool_call_index})
                            yield _make_openai_chunk(response_id, model_display, tool_calls=[tool_payload])
                            tool_call_index += 1
                            got_tool_call = True

                        if not got_text and not got_tool_call:
                            detail = f"finishReason={finish_raw or '无'}"
                            if blocked_msg:
                                detail += f"；promptFeedback 拦截：{blocked_msg}"
                            desc = "只返回了思考、未返回正文" if got_thought else "未返回任何内容"
                            hint = (_THINKING_RUNAWAY_HINT if (got_thought and not strip_thoughts) else _NO_BODY_HINT)
                            print(f"❌ [Studio 空正文报错] 模型={base_model_name} (项目={project_id}) | 上游{desc}（{detail}）| 建议：{hint}")
                            print(f"🔎 [Studio 诊断] 原始响应样本：\n{sampler.dump()}")
                            is_synth_retry = bool(synth_tool_name and not blocked_msg)
                            raise CookieAttemptError(
                                400 if blocked_msg else 502,
                                f"上游{desc}（{detail}，{'将自动重试' if is_synth_retry else '不可重试'}）。{hint}",
                                is_retryable=is_synth_retry,
                                is_auth_or_billing=False,
                            )

                        if prefill_text and got_text and not prefill_emitted:
                            prefill_emitted = True
                            yield _make_openai_chunk(response_id, model_display, content=prefill_text)
                        tail = deduper.flush()
                        if tail:
                            stream_out_chars += len(tail)
                            _append_merged_ordinary_meta(
                                stream_ordinary_metadata,
                                stream_part_order,
                                ordinary_part_metadata("text", tail, None),
                            )
                            yield _make_openai_chunk(response_id, model_display, content=tail)

                        silent_eof_warning = bool(
                            not finish_raw
                            and not got_tool_call
                            and not fc_assembler.synthetic_halted
                            and had_unclosed_synth
                        )
                        final_fr_stream = (
                            "tool_calls"
                            if got_tool_call
                            else ("stop" if fc_assembler.synthetic_halted else _map_finish_reason(finish_raw))
                        )

                        final_extra = None
                        if stream_ordinary_metadata:
                            last_signed = next(
                                (item for item in reversed(stream_ordinary_metadata) if item.get("thought_signature")),
                                None,
                            )
                            if got_tool_call or last_signed:
                                google: Dict[str, Any] = {"ordinary_parts": list(stream_ordinary_metadata)}
                                if got_tool_call:
                                    google["part_order"] = list(stream_part_order)
                                if last_signed:
                                    google["thought_signature"] = last_signed["thought_signature"]
                                    google["thought_signature_part"] = last_signed["kind"]
                                final_extra = {"google": google}
                                if (
                                    not synth_tool_name
                                    and not fc_assembler.synthetic_hit
                                    and not prefill_text
                                    and not got_tool_call
                                    and not pending_stream_imgs
                                    and final_fr_stream == "stop"
                                    and not silent_eof_warning
                                    and last_signed
                                    and last_signed.get("kind") in ("text", "signature_only")
                                ):
                                    _ck_raw_txt = "".join(
                                        (it.get("text") or "") for it in stream_ordinary_metadata if it.get("kind") == "text"
                                    )
                                    if "data:image/" not in _ck_raw_txt:
                                        text_signature_store.put(
                                            base_model_name, _ck_raw_txt, last_signed["thought_signature"], last_signed["kind"]
                                        )

                        yield _make_openai_chunk(
                            response_id,
                            model_display,
                            extra_content=final_extra,
                            finish_reason=final_fr_stream,
                        )

                        stream_end_t0 = time.monotonic()
                        raw_out_for_count = (
                            "".join(raw_synth_chunks)
                            if (fc_assembler.synthetic_hit or raw_synth_chunks)
                            else "".join(raw_text_chunks)
                        )
                        usage_meta = await _resolve_studio_usage_meta(
                            usage_meta,
                            client=client,
                            headers=req_headers,
                            project_id=project_id,
                            model_name=base_model_name,
                            prompt_task=prompt_count_task,
                            prompt_variables=active_vars,
                            raw_thought_text="".join(raw_thought_chunks),
                            raw_output_text=raw_out_for_count,
                            output_images=stream_output_images,
                            output_tool_calls=stream_output_tool_calls,
                        )
                        p_u_s, th_u_s, out_u_s, _ = _extract_studio_usage_detail(usage_meta)
                        usage = _record_studio_usage(usage_meta)
                        if telemetry is not None:
                            # Cookie 通道开启抗截断且未流式回传思考时，上游以单帧整包返回 functionCall，自动标记为整包耗时以防出现“吐 0.0s”
                            if (
                                fc_assembler.synthetic_hit
                                and not saw_thought_stream
                                and first_tok_t0 is not None
                                and (stream_end_t0 - first_tok_t0) < 0.08
                            ):
                                telemetry["is_unary"] = True
                                telemetry["ttft"] = None
                                telemetry["gen_time"] = max(0.0, stream_end_t0 - stream_req_t0)
                            elif first_tok_t0 is not None:
                                telemetry["ttft"] = max(0.0, first_tok_t0 - stream_req_t0)
                                telemetry["gen_time"] = max(0.0, stream_end_t0 - first_tok_t0)
                            else:
                                telemetry["ttft"] = None
                                telemetry["gen_time"] = max(0.0, stream_end_t0 - stream_req_t0)
                            telemetry["saw_thought_stream"] = saw_thought_stream
                            telemetry["first_body_ttft"] = (
                                max(0.0, first_body_t0 - stream_req_t0)
                                if (first_body_t0 is not None and not telemetry.get("is_unary"))
                                else None
                            )
                            telemetry["body_stream_time"] = (
                                max(0.0, (last_body_t0 or stream_end_t0) - first_body_t0)
                                if (first_body_t0 is not None and not telemetry.get("is_unary"))
                                else 0.0
                            )
                            telemetry["body_chunk_count"] = 0 if telemetry.get("is_unary") else body_chunk_count
                            telemetry["first_body_chars"] = 0 if telemetry.get("is_unary") else first_body_chars
                            telemetry["finish_reason"] = final_fr_stream
                            telemetry["raw_finish_reason"] = str(finish_raw or "")
                            telemetry["tool_calls"] = bool(got_tool_call)
                            telemetry["out_chars"] = stream_out_chars
                            telemetry["has_usage"] = bool(p_u_s > 0 or th_u_s > 0 or out_u_s > 0)
                            telemetry["p_tk"] = p_u_s
                            telemetry["cached_tk"] = _extract_studio_cached_tokens(usage_meta, p_u_s)
                            telemetry["th_tk"] = th_u_s
                            telemetry["out_tk"] = out_u_s
                        if want_usage:
                            yield _make_usage_chunk(response_id, model_display, usage)

                        yield "data: [DONE]\n\n"
                        elapsed = time.time() - start_time
                        if debug_outbound:
                            print(f"🔎 [Studio 尾包原始结构] {sampler.dump()}")
                        if fc_assembler.synthetic_halted:
                            _ck_h_fin = fc_assembler.synthetic_halt_reason or "闭合溢出"
                            print(f"⚠️ [Studio] {base_model_name} | 抗截断保护提前收口（{_ck_h_fin}）| 耗时 {elapsed:.1f}s")
                        elif silent_eof_warning:
                            print(f"⚠️ [Studio] {base_model_name} | 上游静默断流（未收到 finishReason 且 compose_reply 未闭合）| 耗时 {elapsed:.1f}s")
                        elif final_fr_stream == "length":
                            _ck_fr_note = f"上游={finish_raw}" if finish_raw else "上游=length"
                            print(f"⚠️ [Studio] {base_model_name} | 流式传输中断（{_ck_fr_note}）| 耗时 {elapsed:.1f}s")
                        else:
                            print(f"✅ [Studio] {base_model_name} | 流式传输顺利完毕 | 耗时 {elapsed:.1f}s")
                    finally:
                        _cancel_task_quietly(prompt_count_task)

            return StreamingResponse(stream_generator_once(), media_type="text/event-stream")

        # ---------- 3. 非流式（整包 POST 返回） ----------
        if telemetry is not None:
            telemetry["is_unary"] = True
            telemetry["mode_label"] = "🖼️ 生图非流" if is_image else "📦 非流式"
        try:
            body = await build_batch_graphql_body_async(
                project_id, base_model_name, request_obj,
                prefill_active=prefill_active, force_search=force_builtin_search,
                native_tools=True, sandbox_spec=sandbox_spec, enable_stream_fc_args=False,
            )
            req_headers = build_headers(_get_cookie_string()) or headers
            if debug_outbound:
                from api_helpers import print_outbound_debug_report
                outbound_cfg = dict(body["variables"].get("generationConfig", {}))
                if "tools" in body["variables"]:
                    outbound_cfg["tools"] = body["variables"]["tools"]
                if "toolConfig" in body["variables"]:
                    outbound_cfg["toolConfig"] = body["variables"]["toolConfig"]
                print_outbound_debug_report(
                    channel="Studio(Cookie)",
                    model_name=base_model_name,
                    gen_config_dict=outbound_cfg,
                    messages=request_obj.messages,
                    prefill_text=prefill_text,
                )

            ns_post_t0 = time.monotonic()
            async with httpx.AsyncClient(**client_kwargs) as client:
                active_vars_ns = body.get("variables")
                prompt_count_task_ns = _start_prompt_count_task(
                    client, req_headers, project_id, base_model_name, active_vars_ns
                )
                try:
                    post_task = asyncio.create_task(
                        client.post(BATCH_GRAPHQL_URL, headers=req_headers, json=body)
                    )
                    while not post_task.done():
                        await asyncio.sleep(0.5)
                        if await fastapi_request.is_disconnected():
                            if telemetry is not None:
                                telemetry["cancelled"] = True
                            post_task.cancel()
                            try:
                                await post_task
                            except (asyncio.CancelledError, Exception):
                                pass
                            return JSONResponse(
                                status_code=499,
                                content=create_openai_error_response(499, "客户端已断开连接，请求已取消。", "client_closed_request"),
                            )
                    response = await post_task

                    if (native_custom_tools or sandbox_spec.enabled) and _native_tool_error_response(response.status_code, response.text):
                        synth_tool_name = ""
                        if telemetry is not None:
                            telemetry["sandbox"] = False
                        resolved_fallback = await _build_clean_fallback_body()
                        print("⚠️ [Studio] 当前模型/协议拒绝原生函数 Schema；已自动剥离控制指令并降级为文本工具观测。")
                        _cancel_task_quietly(prompt_count_task_ns)
                        active_vars_ns = resolved_fallback.get("variables") if isinstance(resolved_fallback, dict) else active_vars_ns
                        prompt_count_task_ns = _start_prompt_count_task(
                            client, req_headers, project_id, base_model_name, active_vars_ns
                        )
                        ns_post_t0 = time.monotonic()
                        response = await client.post(BATCH_GRAPHQL_URL, headers=req_headers, json=resolved_fallback)
                    ns_post_elapsed = max(0.0, time.monotonic() - ns_post_t0)

                    if response.status_code != 200:
                        clean_msg = _extract_clean_error_message(response.text)
                        diag = _diagnose_studio_error(clean_msg, response.status_code)
                        is_auth = (
                            response.status_code in (401, 403)
                            or _is_cookie_expired_error(clean_msg)
                            or _is_project_error(clean_msg)
                        )
                        hint = _get_auth_or_project_hint(clean_msg, response.status_code) if is_auth else ""
                        is_ret = (not is_auth) and (
                            response.status_code in (429, 500, 502, 503, 504) or _is_retryable_error(clean_msg)
                        )
                        raise CookieAttemptError(
                            response.status_code,
                            f"HTTP {response.status_code}（{diag}）：{clean_msg}{hint}",
                            is_retryable=is_ret,
                            is_auth_or_billing=is_auth,
                        )

                    full_text, raw_text_only_ns, reasoning_text, safety_html = "", "", "", ""
                    tool_calls, ordinary_metadata, part_order = [], [], []
                    message_extra, retry_error, fatal_error, auth_error = None, None, None, None
                    usage_meta, finish_raw, blocked_msg = None, None, None
                    sampler = _RawSampler()
                    fc_assembler = FunctionCallStreamAssembler(
                        synthetic_tool_name=synth_tool_name, prefill_text=prefill_text
                    )
                    synth_text = ""

                    class _FakeResponse:
                        def __init__(self, text):
                            self._text = text
                        async def aiter_text(self):
                            yield self._text

                    pending_nonstream_imgs: list[bytes] = []
                    nonstream_output_images: list[dict] = []
                    nonstream_output_tool_calls: list[dict] = []
                    is_img_sig_model_ns = _is_image_signature_model(base_model_name)
                    ns_img_lead_chunks: list[str] = []
                    ns_img_lead_sig: Optional[bytes] = None
                    ns_seen_img = False
                    ns_first_img_b: Optional[bytes] = None
                    async for obj in _iter_json_objects(_FakeResponse(response.text)):
                        sampler.add(obj)
                        for event_type, data in _extract_from_results(obj):
                            if event_type == "text":
                                if fc_assembler.synthetic_hit:
                                    continue
                                full_text += data
                                raw_text_only_ns += data
                                if is_img_sig_model_ns and not ns_seen_img and data:
                                    ns_img_lead_chunks.append(data)
                                _append_merged_ordinary_meta(
                                    ordinary_metadata, part_order, ordinary_part_metadata("text", data, None)
                                )
                            elif event_type == "thought":
                                reasoning_text += data
                                if not strip_thoughts:
                                    _append_merged_ordinary_meta(
                                        ordinary_metadata, part_order, ordinary_part_metadata("thought", data, None)
                                    )
                            elif event_type == "image":
                                img_md = data["markdown"] if isinstance(data, dict) else str(data)
                                img_b = data.get("raw_bytes", b"") if isinstance(data, dict) else b""
                                is_th_img_ns = bool(data.get("is_thought")) if isinstance(data, dict) else False
                                if is_th_img_ns:
                                    reasoning_text += img_md
                                    if not strip_thoughts:
                                        _append_merged_ordinary_meta(
                                            ordinary_metadata, part_order, ordinary_part_metadata("thought", img_md, None)
                                        )
                                else:
                                    ns_seen_img = True
                                    if img_b:
                                        pending_nonstream_imgs.append(img_b)
                                        if ns_first_img_b is None:
                                            ns_first_img_b = img_b
                                    if isinstance(data, dict) and data.get("mime_type") and data.get("b64"):
                                        nonstream_output_images.append({"mimeType": data["mime_type"], "data": data["b64"]})
                                    full_text += img_md
                                    _append_merged_ordinary_meta(
                                        ordinary_metadata, part_order, ordinary_part_metadata("text", img_md, None)
                                    )
                            elif event_type == "function_call":
                                completed_calls, s_delta, s_sig = fc_assembler.feed_with_synthetic(
                                    data, thought_signature=_signature_bytes_from_wire(data.get("thought_signature")),
                                )
                                if s_delta or s_sig:
                                    if s_delta:
                                        synth_text += s_delta
                                    _append_merged_ordinary_meta(
                                        ordinary_metadata, part_order, ordinary_part_metadata("text", s_delta, s_sig)
                                    )
                                    if s_sig:
                                        message_extra = thought_signature_extra(s_sig, "text")
                                for c_item in completed_calls:
                                    nonstream_output_tool_calls.append({
                                        "name": c_item.get("name") or "",
                                        "args": c_item.get("args") or {},
                                    })
                                    part_order.append({"type": "tool_call", "index": len(tool_calls)})
                                    tool_calls.append(_openai_tool_call(response_id, len(tool_calls), c_item))
                            elif event_type == "thought_signature":
                                sig = _signature_bytes_from_wire(data.get("value"))
                                if sig:
                                    fc_assembler.note_turn_signature(sig)
                                    if tool_calls:
                                        f_id = tool_calls[0].get("id")
                                        if f_id:
                                            rec_chk = signature_store.get_record(f_id)
                                            if rec_chk is None or rec_chk.state is not SignatureState.SIGNED:
                                                signature_store.put_record(
                                                    f_id, SignatureRecord(SignatureState.SIGNED, sig)
                                                )
                                if sig and pending_nonstream_imgs:
                                    for ib in pending_nonstream_imgs:
                                        if not image_signature_store.get(ib):
                                            image_signature_store.put(ib, sig)
                                if sig:
                                    p_kind = data.get("part_kind")
                                    if is_img_sig_model_ns and not ns_seen_img and ns_img_lead_sig is None and p_kind in ("text", "signature_only"):
                                        ns_img_lead_sig = sig
                                    message_extra = thought_signature_extra(sig, p_kind)
                                    can_attach_prev = (
                                        p_kind in ("text", "thought")
                                        and bool(ordinary_metadata)
                                        and bool(part_order)
                                        and part_order[-1].get("type") == "ordinary"
                                        and part_order[-1].get("index") == len(ordinary_metadata) - 1
                                        and ordinary_metadata[-1].get("kind") == p_kind
                                        and not ordinary_metadata[-1].get("thought_signature")
                                    )
                                    if can_attach_prev:
                                        ordinary_metadata[-1]["thought_signature"] = _encode_wire_signature(sig)
                                    else:
                                        _append_merged_ordinary_meta(
                                            ordinary_metadata,
                                            part_order,
                                            ordinary_part_metadata("signature_only", "", sig),
                                        )
                            elif event_type == "finish":
                                finish_raw = data
                            elif event_type == "safety":
                                safety_html = _safety_html_if_enabled(data)
                            elif event_type == "blocked":
                                blocked_msg = data
                            elif event_type == "usage":
                                usage_meta = data
                            elif event_type == "error":
                                clean_em = _extract_clean_error_message(data)
                                diag = _diagnose_studio_error(clean_em, 200)
                                if (_is_cookie_expired_error(clean_em) or _is_project_error(clean_em)) and not full_text.strip() and not synth_text.strip() and not tool_calls:
                                    hint = _get_auth_or_project_hint(clean_em, 200)
                                    auth_error = f"{diag} — {clean_em}{hint}"
                                    break
                                if _is_retryable_error(clean_em) and not full_text.strip() and not synth_text.strip() and not tool_calls:
                                    retry_error = f"{diag} — {clean_em}"
                                    break
                                fatal_error = f"{diag} — {clean_em}"

                    tail_synth = fc_assembler.flush_synthetic_tail()
                    tail_sig = fc_assembler.pop_synth_signature()
                    if tail_synth or tail_sig:
                        if tail_synth:
                            synth_text += tail_synth
                        _append_merged_ordinary_meta(
                            ordinary_metadata, part_order, ordinary_part_metadata("text", tail_synth, tail_sig)
                        )
                        if tail_sig:
                            message_extra = thought_signature_extra(tail_sig, "text")
                    synth_extra_halted_ns: list[str] = []
                    for c_item in fc_assembler.flush():
                        if synth_tool_name and c_item.get("name") == synth_tool_name:
                            extra_s = extract_synthetic_content(
                                c_item.get("args"),
                                emit_tool_name=synth_tool_name,
                                prefill_text=prefill_text,
                                halted_out=synth_extra_halted_ns,
                            )
                            if extra_s:
                                synth_text += extra_s
                                _append_merged_ordinary_meta(
                                    ordinary_metadata,
                                    part_order,
                                    ordinary_part_metadata("text", extra_s, c_item.get("thought_signature")),
                                )
                            continue
                        nonstream_output_tool_calls.append({
                            "name": c_item.get("name") or "",
                            "args": c_item.get("args") or {},
                        })
                        part_order.append({"type": "tool_call", "index": len(tool_calls)})
                        tool_calls.append(_openai_tool_call(response_id, len(tool_calls), c_item))
                    if synth_text or fc_assembler.synthetic_hit:
                        full_text = synth_text
                        if fc_assembler.synthetic_hit and not synth_text:
                            ordinary_metadata = [m for m in ordinary_metadata if m.get("kind") != "text"]

                    got_text = bool(full_text.strip() or (prefill_text and full_text))
                    got_output = got_text or bool(tool_calls)

                    if not got_output:
                        if auth_error:
                            raise CookieAttemptError(403, auth_error, is_retryable=False, is_auth_or_billing=True)
                        if retry_error:
                            raise CookieAttemptError(503, retry_error, is_retryable=True, is_auth_or_billing=False)
                        if fatal_error:
                            raise CookieAttemptError(400, fatal_error, is_retryable=False, is_auth_or_billing=False)

                        detail = f"finishReason={finish_raw or '无'}"
                        if blocked_msg:
                            detail += f"；promptFeedback 拦截：{blocked_msg}"
                        desc = "只返回了思考、未返回正文" if reasoning_text else "未返回任何内容"
                        hint = (_THINKING_RUNAWAY_HINT if (reasoning_text and not strip_thoughts) else _NO_BODY_HINT)
                        print(f"❌ [Studio 空正文报错] 模型={base_model_name} (项目={project_id}) | 上游{desc}（{detail}）| 建议：{hint}")
                        print(f"🔎 [Studio 诊断] 原始响应样本：\n{sampler.dump()}")
                        is_synth_retry = bool(synth_tool_name and not blocked_msg)
                        raise CookieAttemptError(
                            400 if blocked_msg else 502,
                            f"上游{desc}（{detail}，{'将自动重试' if is_synth_retry else '不可重试'}）。{hint}",
                            is_retryable=is_synth_retry,
                            is_auth_or_billing=False,
                        )

                    raw_out_for_count_ns = synth_text if (synth_text or fc_assembler.synthetic_hit) else raw_text_only_ns
                    usage_meta = await _resolve_studio_usage_meta(
                        usage_meta,
                        client=client,
                        headers=req_headers,
                        project_id=project_id,
                        model_name=base_model_name,
                        prompt_task=prompt_count_task_ns,
                        prompt_variables=active_vars_ns,
                        raw_thought_text=reasoning_text,
                        raw_output_text=raw_out_for_count_ns,
                        output_images=nonstream_output_images,
                        output_tool_calls=nonstream_output_tool_calls,
                    )
                finally:
                    _cancel_task_quietly(prompt_count_task_ns)

            if fatal_error:
                pub_fatal = sanitize_public_error_message(502, str(fatal_error))
                full_text += f"\n\n[请求中断] {pub_fatal}"
            if prefill_text and got_text:
                full_text = prefill_text + strip_prefill_overlap(prefill_text, full_text)
            finish_reason = (
                "tool_calls"
                if tool_calls
                else ("stop" if (fc_assembler.synthetic_halted or bool(synth_extra_halted_ns)) else _map_finish_reason(finish_raw))
            )
            elapsed = time.time() - start_time
            print(f"✅ [Studio] {base_model_name} | {len(full_text)} 字符 | {elapsed:.1f}s")

            p_u_ns, th_u_ns, out_u_ns, _ = _extract_studio_usage_detail(usage_meta)
            usage = _record_studio_usage(usage_meta)
            if telemetry is not None:
                telemetry["gen_time"] = ns_post_elapsed
                telemetry["finish_reason"] = finish_reason
                telemetry["raw_finish_reason"] = str(finish_raw or "")
                telemetry["tool_calls"] = bool(tool_calls)
                telemetry["out_chars"] = len(full_text)
                telemetry["has_usage"] = bool(p_u_ns > 0 or th_u_ns > 0 or out_u_ns > 0)
                telemetry["p_tk"] = p_u_ns
                telemetry["cached_tk"] = _extract_studio_cached_tokens(usage_meta, p_u_ns)
                telemetry["th_tk"] = th_u_ns
                telemetry["out_tk"] = out_u_ns
            content_value = full_text + safety_html
            message_obj = {"role": "assistant", "content": content_value if content_value else None}
            if reasoning_text and not strip_thoughts:
                message_obj["reasoning_content"] = reasoning_text
            if tool_calls:
                message_obj["tool_calls"] = tool_calls
            if ordinary_metadata:
                if message_extra is None:
                    message_extra = {"google": {}}
                google = message_extra.setdefault("google", {})
                google["ordinary_parts"] = ordinary_metadata
                if tool_calls:
                    google["part_order"] = part_order
            if message_extra:
                message_obj["extra_content"] = message_extra
                if (
                    not synth_tool_name
                    and not fc_assembler.synthetic_hit
                    and not prefill_text
                    and not fatal_error
                    and finish_reason == "stop"
                    and not tool_calls
                    and not pending_nonstream_imgs
                    and "data:image/" not in full_text
                ):
                    _ns_g = (message_extra.get("google") or {})
                    _ns_sig = _ns_g.get("thought_signature")
                    _ns_kind = _ns_g.get("thought_signature_part") or "text"
                    if _ns_sig and _ns_kind in ("text", "signature_only"):
                        text_signature_store.put(base_model_name, full_text, _ns_sig, _ns_kind)
            if (
                is_img_sig_model_ns
                and ns_img_lead_chunks
                and ns_img_lead_sig
                and not prefill_text
                and not fatal_error
                and finish_reason == "stop"
            ):
                image_lead_text_signature_store.put(
                    base_model_name,
                    "".join(ns_img_lead_chunks),
                    ns_img_lead_sig,
                    image_data=ns_first_img_b,
                )

            return JSONResponse(content={
                "id": response_id,
                "object": "chat.completion",
                "created": int(time.time()),
                "model": model_display,
                "choices": [{
                    "index": 0,
                    "message": message_obj,
                    "finish_reason": finish_reason,
                }],
                "usage": usage,
            })

        except ( asyncio.CancelledError, CookieAttemptError ):
            raise
        except Exception as e:
            err_msg = f"{type(e).__name__}: {e}"
            is_ret = (
                isinstance(e, (httpx.TransportError, httpx.TimeoutException, TimeoutError, ConnectionError))
                or _is_retryable_error(err_msg)
                or "timeout" in err_msg.lower()
            )
            raise CookieAttemptError(
                502 if is_ret else 500,
                f"Studio 代理异常: {err_msg}",
                is_retryable=is_ret,
                is_auth_or_billing=False,
            )

    async def chat_completions(self, request_obj: OpenAIRequest, fastapi_request: Request):
        from api_helpers import execute_unified_completion
        return await execute_unified_completion(
            request_obj=request_obj,
            fastapi_request=fastapi_request,
            primary_channel="cookie",
            cookie_upstream=self,
        )
