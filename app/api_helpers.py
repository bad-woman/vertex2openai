import asyncio
import json
import random
import time
from typing import Any, Dict, List, Optional

from fastapi.responses import JSONResponse, StreamingResponse
from google.genai import types

from models import OpenAIRequest
from message_processing import (
    convert_to_openai_format,
    PrefillDeduper,
)
import config as app_config
import model_capabilities as mc
from runtime_state import app_state
from schema_validation import SchemaValidationError, validate_request_schemas
from logger import stats
from error_utils import (
    get_retry_settings,
    _mask_key_short,
    redact_sensitive_text,
    sanitize_public_error_message,
    create_openai_error_response,
    _diagnose_express_error,
    extract_upstream_error,
    extract_retry_after_seconds,
    _describe_empty_gemini_response,
    is_retryable_exception,
    is_express_auth_or_billing_error,
    is_location_unsupported_error,
    is_location_pin_failure,
    _emit_credential_invalid_warning,
    _DEBUG_OPAQUE_KEYS,
    _compact_debug_str,
    _compact_debug_obj,
    _summ_obj,
    _RawSampler,
)
from call_tracker import (
    _um_get_int,
    _extract_raw_usage_fields,
    _extract_cached_tokens,
    _extract_initial_prompt_tokens,
    _build_openai_usage_dict,
    _reconcile_usage_counts,
    _extract_usage_detail,
    _extract_usage,
    _record_usage,
    _short_cred_name,
    _format_thinking_for_record,
    _chunk_has_model_token,
    CallTraceTracker,
)
from generation_helpers import (
    _strip_json_schema_meta,
    _sdk_supports_params_json_schema,
    _USE_PARAMS_JSON_SCHEMA,
    _sdk_supports_response_json_schema,
    _USE_RESPONSE_JSON_SCHEMA,
    _sdk_supports_auto_continuation,
    _SDK_SUPPORTS_AUTO_CONTINUATION,
    adapt_unsupported_thinking_config,
    _safety_score_enabled,
    create_generation_config,
    extract_gemini_chunk_debug_dict,
    _format_preview,
    _plain_text_preview,
    print_outbound_debug_report,
    wants_usage,
    make_usage_chunk,
    is_gemini_response_valid,
    _format_assembled_tool_call,
    ToolCallIndexer,
    convert_chunk_to_openai,
    _chunk_openai_response_dict_for_sse,
    _prepend_prefill,
    _dedup_sse_chunk_content,
    _strip_sse_reasoning_chunk,
    _extract_sse_body_char_count,
    _sse_chunk_has_visible_body,
)
from signature_store import text_signature_store
from synthetic_wrapper import (
    extract_synthetic_content,
    is_malformed_tool_finish,
    is_stream_fc_args_unsupported_error,
    make_bad_woman_response_id,
    strip_stream_fc_args_from_config,
)


# (错误诊断与重试退避工具已抽离至 error_utils.py，用量与调用追踪已抽离至 call_tracker.py，
#  生成参数配置、出站调试、工具调用流聚合与 SSE 帧转换已抽离至 generation_helpers.py，
#  以上符号均已在顶部保持同名兼容再导出。)


class _MalformedSandboxFallback(Exception):
    """内部控制流异常：当抗截断沙箱在尚未产出任何可见正文前触发 MALFORMED_FUNCTION_CALL 时，0 等待就地切换为无沙箱原生模式重连。"""
    pass


# 进程内按 (model, location) 缓存 404 / 不支持的区域（TTL 30 分钟），避免每次请求重复撞 404
_UNSUPPORTED_LOCATION_TTL_SECONDS = 1800.0
_UNSUPPORTED_MODEL_LOCATIONS: Dict[tuple[str, str], float] = {}


def _location_cache_key(model_name: str, location: str) -> tuple[str, str]:
    return (mc._strip_known_suffixes(model_name), str(location or "").strip().lower())


def mark_model_location_unsupported(
    model_name: str,
    location: str,
    *,
    ttl_seconds: float = _UNSUPPORTED_LOCATION_TTL_SECONDS,
) -> None:
    """记录某模型在指定区域返回 404/不支持（进程内短期记忆，默认 30 分钟）。"""
    m_key, loc_key = _location_cache_key(model_name, location)
    if not m_key or not loc_key:
        return
    now = time.monotonic()
    expired = [k for k, exp in _UNSUPPORTED_MODEL_LOCATIONS.items() if exp <= now]
    for k in expired:
        _UNSUPPORTED_MODEL_LOCATIONS.pop(k, None)
    _UNSUPPORTED_MODEL_LOCATIONS[(m_key, loc_key)] = now + max(1.0, float(ttl_seconds))


def is_model_location_unsupported(model_name: str, location: str) -> bool:
    """检查某模型在指定区域是否处于 404/不支持的短期拉黑期内。"""
    m_key, loc_key = _location_cache_key(model_name, location)
    if not m_key or not loc_key:
        return False
    exp = _UNSUPPORTED_MODEL_LOCATIONS.get((m_key, loc_key))
    if exp is None:
        return False
    if exp <= time.monotonic():
        _UNSUPPORTED_MODEL_LOCATIONS.pop((m_key, loc_key), None)
        return False
    return True


def clear_unsupported_model_locations() -> None:
    """清空进程内模型-区域 404 短期记忆缓存。"""
    _UNSUPPORTED_MODEL_LOCATIONS.clear()


_THINKING_CUTOFF_REWRITE_NUDGE = (
    "\n\n[Note: The previous attempt ran out of output length before delivering any reply text. "
    "Start writing the user-visible answer directly and keep any internal reasoning brief.]"
)


def _is_max_tokens_finish(resp_or_chunk: Any) -> bool:
    """检查上游响应或分片是否带有 MAX_TOKENS 结束原因。"""
    cands = getattr(resp_or_chunk, "candidates", None) or []
    for cand in cands:
        fr = getattr(cand, "finish_reason", None)
        if fr is not None:
            fr_str = str(getattr(fr, "name", fr) or "").strip().upper()
            if fr_str == "MAX_TOKENS":
                return True
    return False


def _with_brief_reasoning_nudge(contents: List[Any]) -> List[Any]:
    """在最后一条 user 消息末尾追加简短的精简思考重写提示（用于 0 正文即撞上 MAX_TOKENS 的 1 次自动自愈重写）。"""
    if not contents:
        return contents
    cloned = list(contents)
    for idx in range(len(cloned) - 1, -1, -1):
        c_item = cloned[idx]
        if getattr(c_item, "role", None) == "user" and getattr(c_item, "parts", None) is not None:
            new_parts = list(c_item.parts) + [types.Part.from_text(text=_THINKING_CUTOFF_REWRITE_NUDGE)]
            cloned[idx] = types.Content(role="user", parts=new_parts)
            return cloned
    cloned.append(types.Content(role="user", parts=[types.Part.from_text(text=_THINKING_CUTOFF_REWRITE_NUDGE.strip())]))
    return cloned


# ============================================================
# 统一多 Key 轮询 + 跨通道（Express ↔ Cookie）主备重试调度引擎
# (CallTraceTracker 及凭证/思考格式化已抽离至 call_tracker.py)
# ============================================================


async def execute_unified_completion(
    request_obj: OpenAIRequest,
    fastapi_request: Any,
    primary_channel: str = "express",
    express_upstream: Any = None,
    cookie_upstream: Any = None,
    forced_target: Optional[dict] = None,
    disable_retries: bool = False,
    result_meta: Optional[dict] = None,
):
    """统一调度器：
    - 方案 A 主备顺序：以 primary_channel 为主通道，当 cross_channel_fallback 开启时将另一通道纳入轮询周期尾部；
    - 多 Key 自动轮询：每次重试自动切换到下一个健康的 Express Key（动态绑定各自的 Project ID）或 Cookie；
    - 定向单凭证实测：传入 forced_target 时仅使用指定 Key 或 Cookie，不切换全局主通道、不触发跨通道兜底；
    - 坏凭证自动隔离与红色告警：401/403/欠费凭证当次隔离跳过并提示删除/更换；
    - 严格遵守 retry_backoff_seconds 退避间隔。
    """
    eff_primary = (forced_target.get("channel") if isinstance(forced_target, dict) else None) or primary_channel
    tracker = CallTraceTracker(request_obj, eff_primary)

    def _touch_meta(**kw: Any) -> None:
        if result_meta is not None:
            for mk, mv in kw.items():
                if mv is not None:
                    result_meta[mk] = mv

    try:
        validate_request_schemas(request_obj)
    except SchemaValidationError as exc:
        _touch_meta(channel=eff_primary, error_code=400, error_message=str(exc))
        tracker.finalize_error(400, str(exc), preflight=True)
        return JSONResponse(
            status_code=400,
            content=create_openai_error_response(400, str(exc), "invalid_request_error"),
        )

    if express_upstream is None:
        from upstreams.express_sdk import ExpressSDKUpstream
        express_upstream = ExpressSDKUpstream()
    if cookie_upstream is None:
        from upstreams.cookie_proxy import CookieProxyUpstream
        cookie_upstream = CookieProxyUpstream()

    cookie_ready, _, cookie_pid, _, cookie_err_code, cookie_err_msg = cookie_upstream.check_cookie_ready()
    cookie_target = {
        "channel": "cookie",
        "id": "cookie",
        "label": f"Studio Cookie 直连 (项目={cookie_pid})",
    } if cookie_ready else None

    base_targets: List[dict] = []
    if isinstance(forced_target, dict):
        ft_ch = str(forced_target.get("channel") or "").strip().lower()
        if ft_ch == "cookie":
            if cookie_target is None:
                _touch_meta(
                    channel="cookie",
                    cred_short="Studio Cookie",
                    cred_label="Studio Cookie 直连",
                    error_code=cookie_err_code,
                    error_message=cookie_err_msg,
                    admin_error_message=cookie_err_msg,
                )
                print(f"❌ [定向实测 - Cookie] 模型={request_obj.model} | {cookie_err_msg}")
                tracker.finalize_error(cookie_err_code, cookie_err_msg, preflight=True)
                return JSONResponse(
                    status_code=cookie_err_code,
                    content=create_openai_error_response(cookie_err_code, cookie_err_msg, "auth_error"),
                )
            base_targets = [cookie_target]
        elif ft_ch == "express" and isinstance(forced_target.get("key_record"), dict):
            frec = dict(forced_target["key_record"])
            fkey = str(frec.get("key") or "").strip()
            if not fkey:
                err_m = "指定的 Express API Key 为空，请检查凭证配置。"
                _touch_meta(channel="express", error_code=400, error_message=err_m)
                tracker.finalize_error(400, err_m, preflight=True)
                return JSONResponse(
                    status_code=400,
                    content=create_openai_error_response(400, err_m, "invalid_request_error"),
                )
            base_targets = [
                {
                    "channel": "express",
                    "id": f"express:{fkey}",
                    "key_record": frec,
                    "label": f"Express Key #{frec.get('index', 0) + 1} ({_mask_key_short(fkey)} | 项目={frec.get('project_id') or '默认'})",
                }
            ]
        else:
            err_m = "无效的定向实测目标凭证。"
            _touch_meta(channel=eff_primary, error_code=400, error_message=err_m)
            tracker.finalize_error(400, err_m, preflight=True)
            return JSONResponse(
                status_code=400,
                content=create_openai_error_response(400, err_m, "invalid_request_error"),
            )
    else:
        express_key_manager = getattr(fastapi_request.app.state, "express_key_manager", None)
        express_records = express_key_manager.get_ordered_express_records() if express_key_manager else []
        express_targets = [
            {
                "channel": "express",
                "id": f"express:{rec['key']}",
                "key_record": rec,
                "label": f"Express Key #{rec.get('index', 0) + 1} ({_mask_key_short(rec['key'])} | 项目={rec.get('project_id') or '默认'})",
            }
            for rec in express_records
        ]

        cross_fallback = bool(app_state.get_setting("cross_channel_fallback", True))

        if primary_channel == "express":
            base_targets.extend(express_targets)
            if cross_fallback and cookie_target is not None:
                base_targets.append(cookie_target)
            if not base_targets:
                error_msg = (
                    "未配置任何可用的 Express API Key"
                    + ("（且未配置有效 Cookie 兜底）" if cross_fallback else "")
                    + "，请在控制台「通道与凭证」页添加 Express Key。"
                )
                _touch_meta(channel="express", error_code=401, error_message=error_msg, admin_error_message=error_msg)
                print(f"❌ [密钥配置] {error_msg}")
                tracker.finalize_error(401, error_msg, preflight=True)
                return JSONResponse(
                    status_code=401,
                    content=create_openai_error_response(401, error_msg, "authentication_error"),
                )
            if not express_targets and cookie_target is not None:
                print(
                    "🔴 [密钥缺失提醒] 当前处于 Express 模式但未配置任何启用的 Express API Key！"
                    "已自动跨通道切换至 Studio Cookie 直连兜底。👉 请及时在「通道与凭证」页添加 Key 或切换通道。"
                )
        else:
            if cookie_target is not None:
                base_targets.append(cookie_target)
            if cross_fallback and express_targets:
                base_targets.extend(express_targets)
                if cookie_target is None:
                    print(
                        f"🔴 [Cookie 失效提醒] 当前处于 Cookie 直连模式，但 Cookie 未配置或无效（{cookie_err_msg}）！"
                        f"已自动跨通道切换至 Express API Key 池兜底。👉 请及时在「通道与凭证」页更新 Cookie！"
                    )
            if not base_targets:
                _touch_meta(channel="cookie", error_code=cookie_err_code, error_message=cookie_err_msg, admin_error_message=cookie_err_msg)
                print(f"❌ [Studio 鉴权/配置失败] 模型={request_obj.model} | {cookie_err_msg}")
                tracker.finalize_error(cookie_err_code, cookie_err_msg, preflight=True)
                return JSONResponse(
                    status_code=cookie_err_code,
                    content=create_openai_error_response(cookie_err_code, cookie_err_msg, "auth_error"),
                )

    if len(base_targets) > 1:
        pool_desc = " → ".join(t["label"] for t in base_targets)
        print(f"🔑 [凭证轮询池] 本次请求可用凭证共 {len(base_targets)} 个：{pool_desc}")

    express_ctx: Optional[dict] = None
    express_prompt_cache: Optional[List[types.Content]] = None
    express_nosandbox_ctx: Optional[dict] = None
    express_nosandbox_prompt_cache: Optional[List[types.Content]] = None
    sandbox_downgraded: bool = False

    async def _get_express_ctx(no_sandbox: bool = False):
        nonlocal express_ctx, express_prompt_cache, express_nosandbox_ctx, express_nosandbox_prompt_cache
        if no_sandbox:
            if express_nosandbox_ctx is None:
                ctx, err_resp = express_upstream.prepare_express_context(request_obj, disable_sandbox=True)
                if err_resp is not None:
                    return None, None, err_resp
                express_nosandbox_ctx = ctx
                tracker.sync_from_express_ctx(ctx)
                express_nosandbox_prompt_cache = await asyncio.to_thread(
                    ctx["prompt_func"], ctx["request_obj"].messages
                )
            return express_nosandbox_ctx, express_nosandbox_prompt_cache, None

        if express_ctx is None:
            ctx, err_resp = express_upstream.prepare_express_context(request_obj)
            if err_resp is not None:
                return None, None, err_resp
            express_ctx = ctx
            tracker.sync_from_express_ctx(ctx)
            express_prompt_cache = await asyncio.to_thread(
                ctx["prompt_func"], ctx["request_obj"].messages
            )
        return express_ctx, express_prompt_cache, None

    if any(t["channel"] == "express" for t in base_targets):
        _, _, init_err_resp = await _get_express_ctx()
        if init_err_resp is not None:
            tracker.finalize_error(getattr(init_err_resp, "status_code", 400), "请求参数校验失败", preflight=True)
            return init_err_resp

    dead_targets: set[str] = set()
    cursor = 0

    def _pick_next_target() -> Optional[dict]:
        nonlocal cursor
        n = len(base_targets)
        for offset in range(n):
            idx = (cursor + offset) % n
            cand = base_targets[idx]
            if cand["id"] not in dead_targets:
                cursor = (idx + 1) % n
                return cand
        return None

    def _peek_next_target() -> Optional[dict]:
        n = len(base_targets)
        for offset in range(n):
            idx = (cursor + offset) % n
            cand = base_targets[idx]
            if cand["id"] not in dead_targets:
                return cand
        return None

    async def _client_gone() -> bool:
        if tracker.is_live_aborted():
            return True
        if fastapi_request is None:
            return False
        try:
            return await fastapi_request.is_disconnected()
        except Exception:
            return False

    class _ConsoleAbortError(BaseException):
        pass

    class _ManualRetryError(BaseException):
        pass

    abort_evt = asyncio.Event()
    retry_evt = asyncio.Event()
    seen_retry_seq = tracker.get_live_retry_seq()

    if tracker.is_live_aborted():
        abort_evt.set()
    else:
        try:
            _cur_loop = asyncio.get_running_loop()
            tracker.register_cancel_callback(abort_evt.set, _cur_loop)
            tracker.register_retry_callback(retry_evt.set, _cur_loop)
        except RuntimeError:
            pass

    def _consume_manual_retry() -> bool:
        nonlocal seen_retry_seq
        cur_seq = tracker.get_live_retry_seq()
        if retry_evt.is_set() or cur_seq > seen_retry_seq:
            seen_retry_seq = max(seen_retry_seq, cur_seq)
            retry_evt.clear()
            return True
        return False

    def _mark_console_abort_buf() -> None:
        if fastapi_request is not None and hasattr(fastapi_request, "mark_console_aborted"):
            try:
                fastapi_request.mark_console_aborted()
            except Exception:
                pass

    async def _await_or_abort(coro, allow_retry: bool = True):
        if abort_evt.is_set() or tracker.is_live_aborted():
            abort_evt.set()
            try:
                coro.close()
            except Exception:
                pass
            raise _ConsoleAbortError()
        if allow_retry and _consume_manual_retry():
            try:
                coro.close()
            except Exception:
                pass
            raise _ManualRetryError()
        t_op = asyncio.create_task(coro)
        t_ab = asyncio.create_task(abort_evt.wait())
        t_rt = asyncio.create_task(retry_evt.wait()) if allow_retry else None
        waiters = {t_op, t_ab} | ({t_rt} if t_rt is not None else set())
        try:
            done, _ = await asyncio.wait(waiters, return_when=asyncio.FIRST_COMPLETED)
            if t_ab in done and not t_op.done():
                t_op.cancel()
                try:
                    await asyncio.wait_for(t_op, timeout=1.0)
                except (asyncio.CancelledError, asyncio.TimeoutError, StopAsyncIteration, Exception):
                    pass
                raise _ConsoleAbortError()
            if t_rt is not None and t_rt in done and not t_op.done():
                t_op.cancel()
                try:
                    await asyncio.wait_for(t_op, timeout=1.0)
                except (asyncio.CancelledError, asyncio.TimeoutError, StopAsyncIteration, Exception):
                    pass
                _consume_manual_retry()
                raise _ManualRetryError()
            return await t_op
        finally:
            for aux in (t_ab, t_rt):
                if aux is not None and not aux.done():
                    aux.cancel()
                    try:
                        await aux
                    except (asyncio.CancelledError, Exception):
                        pass
            if not t_op.done():
                t_op.cancel()
                try:
                    await asyncio.wait_for(t_op, timeout=0.5)
                except (asyncio.CancelledError, asyncio.TimeoutError, StopAsyncIteration, Exception):
                    pass

    async def _wait_task_step(task: asyncio.Task, step_sec: float = 0.5, allow_retry: bool = True) -> str:
        """等待 task 完成、超时或收到中止/手动重发信号；返回 'abort' | 'retry' | 'none'。"""
        if abort_evt.is_set() or tracker.is_live_aborted():
            return "abort"
        if allow_retry and _consume_manual_retry():
            return "retry"
        t_ab = asyncio.create_task(abort_evt.wait())
        t_rt = asyncio.create_task(retry_evt.wait()) if allow_retry else None
        waiters = {task, t_ab} | ({t_rt} if t_rt is not None else set())
        try:
            done, _ = await asyncio.wait(waiters, timeout=step_sec, return_when=asyncio.FIRST_COMPLETED)
            if (t_ab in done) or abort_evt.is_set() or tracker.is_live_aborted():
                return "abort"
            if t_rt is not None and ((t_rt in done) or _consume_manual_retry()):
                _consume_manual_retry()
                return "retry"
            return "none"
        finally:
            for aux in (t_ab, t_rt):
                if aux is not None and not aux.done():
                    aux.cancel()
                    try:
                        await aux
                    except (asyncio.CancelledError, Exception):
                        pass

    async def _sleep_or_abort(seconds: float, allow_retry: bool = True) -> str:
        """等待退避时间；返回 'abort' | 'retry' | 'none'。"""
        if abort_evt.is_set() or tracker.is_live_aborted():
            return "abort"
        if allow_retry and _consume_manual_retry():
            return "retry"
        if seconds <= 0:
            return "none"
        t_ab = asyncio.create_task(abort_evt.wait())
        t_rt = asyncio.create_task(retry_evt.wait()) if allow_retry else None
        waiters = {t_ab} | ({t_rt} if t_rt is not None else set())
        try:
            done, _ = await asyncio.wait(waiters, timeout=seconds, return_when=asyncio.FIRST_COMPLETED)
            if (t_ab in done) or abort_evt.is_set() or tracker.is_live_aborted():
                return "abort"
            if t_rt is not None and ((t_rt in done) or _consume_manual_retry()):
                _consume_manual_retry()
                return "retry"
            return "none"
        finally:
            for aux in (t_ab, t_rt):
                if aux is not None and not aux.done():
                    aux.cancel()
                    try:
                        await aux
                    except (asyncio.CancelledError, Exception):
                        pass

    class _AbortAwareRequest:
        def __init__(self, inner: Any):
            self._inner = inner

        async def is_disconnected(self) -> bool:
            if abort_evt.is_set() or tracker.is_live_aborted():
                return True
            if self._inner is None:
                return False
            try:
                return await self._inner.is_disconnected()
            except Exception:
                return False

        def __getattr__(self, item: str) -> Any:
            if self._inner is None:
                raise AttributeError(item)
            return getattr(self._inner, item)

    cookie_req = _AbortAwareRequest(fastapi_request)

    max_retries, backoff_sec = get_retry_settings()
    if disable_retries:
        max_retries = 0
    model_profile = mc.get_profile(request_obj.model)
    is_image_request = model_profile["is_image"]
    declared_express_locations = model_profile.get("express_locations")
    allowed_express_locs = (
        {str(x).strip().lower() for x in declared_express_locations if str(x).strip()}
        if isinstance(declared_express_locations, (list, tuple, set)) and declared_express_locations
        else None
    )

    primary_location = str(app_state.get_setting("express_location", "global") or "").strip().lower()
    loc_fallback_enabled = bool(app_state.get_setting("express_location_fallback_enabled", False))
    raw_loc_fallbacks = app_state.get_setting("express_location_fallbacks", []) or []
    raw_location_sequence: List[str] = [primary_location]
    if loc_fallback_enabled and isinstance(raw_loc_fallbacks, list):
        for _floc in raw_loc_fallbacks:
            _fs = str(_floc or "").strip().lower()
            if _fs and _fs not in raw_location_sequence:
                raw_location_sequence.append(_fs)

    # 预过滤掉该模型已知不支持的区域（vertexModels.json 声明 + 进程内 30 分钟 404 缓存）；若全部被过滤则保底保留 primary_location
    location_sequence: List[str] = []
    skipped_cached_locs: List[str] = []
    for _cand_loc in raw_location_sequence:
        if allowed_express_locs is not None and _cand_loc and _cand_loc not in allowed_express_locs:
            continue
        if _cand_loc and is_model_location_unsupported(request_obj.model, _cand_loc):
            skipped_cached_locs.append(_cand_loc)
            continue
        location_sequence.append(_cand_loc)
    if not location_sequence:
        location_sequence = [primary_location]
    elif skipped_cached_locs:
        print(
            f"⏭️ [区域预过滤] 模型 {mc._strip_known_suffixes(request_obj.model)} 已跳过近期 404 区域："
            f"{', '.join(skipped_cached_locs)}（剩余：{' → '.join(x or '默认' for x in location_sequence)}）。"
        )
    location_rotation_active = bool(loc_fallback_enabled and len(location_sequence) > 1 and not disable_retries)
    loc_cycle_idx = 0
    dead_locations: set[str] = set()
    cycle_saw_express_retryable = False

    def _strip_unsupported_thinking_config(cfg: Any, err: Any) -> Optional[dict]:
        return adapt_unsupported_thinking_config(cfg, err)

    def _loc_label(loc: str) -> str:
        return loc if loc else "默认"

    def _current_express_location() -> str:
        if not location_rotation_active:
            return location_sequence[0] if location_sequence else primary_location
        n_locs = len(location_sequence)
        for off in range(n_locs):
            cand_loc = location_sequence[(loc_cycle_idx + off) % n_locs]
            if cand_loc not in dead_locations:
                return cand_loc
        return location_sequence[0] if location_sequence else primary_location

    def _next_live_location_after(cur_idx: int) -> Optional[int]:
        n_locs = len(location_sequence)
        for off in range(1, n_locs + 1):
            idx_c = (cur_idx + off) % n_locs
            if location_sequence[idx_c] not in dead_locations:
                return idx_c
        return None

    def _advance_location_cycle() -> Optional[tuple[str, str]]:
        nonlocal loc_cycle_idx, cycle_saw_express_retryable
        if not location_rotation_active or not cycle_saw_express_retryable:
            cycle_saw_express_retryable = False
            return None
        cycle_saw_express_retryable = False
        prev_loc = _current_express_location()
        nxt_idx = _next_live_location_after(loc_cycle_idx)
        if nxt_idx is None:
            return None
        loc_cycle_idx = nxt_idx
        new_loc = location_sequence[loc_cycle_idx]
        if new_loc != prev_loc:
            return prev_loc, new_loc
        return None

    def _try_rotate_dead_pin_location(
        failed_loc: str,
        e_pin: Exception,
        ctx_obj: dict,
        key_rec: dict,
        target_label: str,
    ) -> Optional[dict]:
        """当当前区域对目标模型返回 404/不支持时，记录 30 分钟进程内缓存；开启整轮换区时拉黑并切至下一个存活区域。"""
        nonlocal loc_cycle_idx
        if not is_location_unsupported_error(e_pin):
            return None
        if failed_loc:
            mark_model_location_unsupported(ctx_obj["base_model_name"], failed_loc)
        if not location_rotation_active:
            return None
        dead_locations.add(failed_loc)
        nxt_idx = _next_live_location_after(loc_cycle_idx)
        if nxt_idx is None:
            return None
        loc_cycle_idx = nxt_idx
        new_loc = location_sequence[loc_cycle_idx]
        if new_loc == failed_loc:
            return None
        _, pin_msg = extract_upstream_error(e_pin)
        print(
            f"↩️ [自动换区] [{target_label}] 区域 {_loc_label(failed_loc)} 不可用（{pin_msg[:300]}），"
            f"已记忆 30 分钟并跳过该区域，立即切至 {_loc_label(new_loc)} 重试。"
        )
        return express_upstream.build_key_call_spec(
            ctx_obj, key_rec, location_override=new_loc
        )

    def _note_target_meta(t: dict, *, location_override: Optional[str] = None, **extra: Any) -> None:
        if result_meta is None:
            return
        krec = t.get("key_record") or {}
        if t.get("channel") == "express":
            raw_loc = _current_express_location() if location_override is None else location_override
            loc_v = _loc_label(str(raw_loc or "").strip())
        else:
            loc_v = "Studio"
        _touch_meta(
            channel=t.get("channel", ""),
            cred_short=_short_cred_name(t),
            cred_label=t.get("label", ""),
            project_id=(krec.get("project_id") or "") if t.get("channel") == "express" else (cookie_pid or ""),
            location=loc_v,
            attempts=int(result_meta.get("attempts") or 0) + 1,
            **extra,
        )
    tried_target_ids_in_cycle: set[str] = set()

    def _compute_smart_retry_wait(
        base_sec: float,
        target_cur: dict,
        target_nxt: dict,
        upstream_retry_after: Optional[float] = None,
        *,
        is_retryable_err: bool = True,
    ) -> float:
        """两档退避等待策略（适配快速模式公共池高频 429，支持外层整圈自动换区）：
        - 情况 A：切换到本轮周期内尚未试过的另一把可用凭证时，仅等 0.3~0.6s 立即换号敲门（保持本轮区域不变）；
        - 情况 B：单凭证原地重试，或所有可用凭证已试满一整轮准备进入下一轮敲门时，
          清空本轮已试集合、按控制台 retry_backoff_seconds（施加 0.8~1.2 随机抖动）退避等待；
          若开启了「429 整轮自动换区」且本轮存在 Express 可重试失败，同步把下一轮整体切换至下一个备用区域。
        """
        nonlocal tried_target_ids_in_cycle, cycle_saw_express_retryable
        if target_cur:
            tried_target_ids_in_cycle.add(target_cur["id"])
            if target_cur.get("channel") == "express" and is_retryable_err:
                cycle_saw_express_retryable = True

        switching_to_fresh_target = bool(
            target_nxt
            and target_cur
            and target_nxt["id"] != target_cur["id"]
            and target_nxt["id"] not in tried_target_ids_in_cycle
        )
        if switching_to_fresh_target:
            return round(random.uniform(0.30, 0.60), 2)

        # 所有存活凭证均已轮试完一圈（或仅配置了单个凭证）：重置本轮集合，若已开启换区则整圈切换下一备用区域
        tried_target_ids_in_cycle.clear()
        rotated = _advance_location_cycle()
        if rotated is not None:
            prev_loc, next_loc = rotated
            seq_desc = " → ".join(_loc_label(x) for x in location_sequence if x not in dead_locations)
            print(
                f"🌍 [自动换区重试] 本轮区域 {_loc_label(prev_loc)} 全部可用凭证均遇限流/繁忙，"
                f"下一轮将整体切换至备用区域 {_loc_label(next_loc)}（当前序列：{seq_desc}）。"
            )
        effective_base = float(base_sec)
        if upstream_retry_after is not None and 0.5 <= upstream_retry_after < effective_base:
            effective_base = upstream_retry_after
        if effective_base < 1.0:
            return round(effective_base, 2)
        return round(effective_base * random.uniform(0.80, 1.20), 2)

    # ============================================================
    # 分支一：流式请求（包含真流式与假流式，支持跨 Key / 跨通道无缝切换）
    # ============================================================
    if request_obj.stream:
        fake_stream_on = bool(app_state.get_setting("fake_streaming", app_config.FAKE_STREAMING_ENABLED))

        try:
            outer_keep_alive_interval = float(app_state.get_setting(
                "fake_streaming_interval", app_config.FAKE_STREAMING_INTERVAL_SECONDS) or 1.0)
        except (TypeError, ValueError):
            outer_keep_alive_interval = 1.0
        outer_keep_alive_interval = max(0.5, outer_keep_alive_interval)

        def _make_keepalive_chunk() -> str:
            if fake_stream_on or is_image_request:
                keep_alive_data = {
                    "id": "chatcmpl-keepalive",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": request_obj.model,
                    "choices": [{"delta": {"content": ""}, "index": 0, "finish_reason": None}],
                }
                return f"data: {json.dumps(keep_alive_data, ensure_ascii=False)}\n\n"
            return ": keep-alive\n\n"

        async def _unified_stream_generator():
            nonlocal sandbox_downgraded
            any_output_yielded = False
            emitted_reasoning_any = False
            thinking_cutoff_rewritten = False
            try:
                if not (fake_stream_on or is_image_request):
                    yield ": keep-alive\n\n"

                attempt = 0
                manual_retries = 0
                max_manual_retries = 20
                while attempt <= max_retries:
                    _consume_manual_retry()
                    if await _client_gone():
                        is_console_ab = abort_evt.is_set() or tracker.is_live_aborted()
                        print(f"ℹ️ [{'实况中止' if is_console_ab else '客户端断开'}] 流式请求前检测到中止信号，停止调用模型 {request_obj.model}。")
                        if is_console_ab:
                            _mark_console_abort_buf()
                        tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=is_console_ab)
                        if is_console_ab:
                            yield "data: [DONE]\n\n"
                        return

                    target = _pick_next_target()
                    if target is None:
                        break

                    tracker.note_attempt_start(target)
                    _note_target_meta(target)
                    has_yielded_output = False
                    has_yielded_visible_body = False
                    attempt_failed = False
                    err_code = 500
                    err_formatted = ""
                    err_retry_after: Optional[float] = None
                    is_retryable = False
                    is_auth_or_billing = False

                    # ---------- 1A. 当前轮次使用 Express Key ----------
                    if target["channel"] == "express":
                        ctx, actual_prompt, _ = await _get_express_ctx(no_sandbox=sandbox_downgraded)
                        active_express_loc = _current_express_location()
                        spec = express_upstream.build_key_call_spec(
                            ctx, target["key_record"], location_override=active_express_loc
                        )
                        current_client = spec["client"]
                        model_to_call = spec["model_to_call"]
                        fallback_model = spec["fallback_model"]
                        fallback_client_factory = spec["fallback_client_factory"]
                        gen_config_dict = ctx["gen_config_dict"]
                        prefill_text = ctx["prefill_text"]
                        exp_req_obj = ctx["request_obj"]
                        synth_tool_name = ctx.get("synthetic_tool_name", "")

                        print(f"🚀 [上游请求] 正在使用 [{target['label']}] 调用 {model_to_call}（请求模型={request_obj.model}）。")

                        if fake_stream_on or is_image_request:
                            if is_image_request and attempt == 0:
                                print("🖼️ [生图保护] 图片模型请求已自动切换为假流式输出。")
                            api_call_task: Optional[asyncio.Task] = None
                            sampler = _RawSampler()

                            async def _cancel_task():
                                nonlocal api_call_task
                                if api_call_task is not None and not api_call_task.done():
                                    api_call_task.cancel()
                                    try:
                                        await api_call_task
                                    except (asyncio.CancelledError, Exception):
                                        pass

                            try:
                                raw_gemini_response = None
                                unary_cfg = strip_stream_fc_args_from_config(gen_config_dict)
                                fake_call_t0 = time.monotonic()
                                bare_fallback_done = False
                                max_pin_tries = min(len(location_sequence) + 2, 9) if location_rotation_active else 3
                                for _pin_try in range(max_pin_tries):
                                    fake_call_t0 = time.monotonic()
                                    api_call_task = asyncio.create_task(
                                        current_client.aio.models.generate_content(
                                            model=model_to_call,
                                            contents=(_with_brief_reasoning_nudge(actual_prompt) if thinking_cutoff_rewritten else actual_prompt),
                                            config=unary_cfg,
                                        )
                                    )
                                    elapsed_hb = 0.0
                                    while not api_call_task.done():
                                        step_sig = await _wait_task_step(api_call_task, 0.5, allow_retry=True)
                                        if step_sig == "retry":
                                            await _cancel_task()
                                            raise _ManualRetryError()
                                        aborted_now = (step_sig == "abort")
                                        if api_call_task.done() and not aborted_now:
                                            break
                                        elapsed_hb += 0.5
                                        if aborted_now or await _client_gone():
                                            is_console_ab = aborted_now or tracker.is_live_aborted()
                                            print(f"🛑 [{'实况中止' if is_console_ab else '客户端断开'}] 假流式等待期间收到中止信号，正在取消上游任务。")
                                            await _cancel_task()
                                            if is_console_ab:
                                                _mark_console_abort_buf()
                                            tracker.finalize_cancelled(partial_output=False, by_console=is_console_ab)
                                            if is_console_ab:
                                                yield "data: [DONE]\n\n"
                                            return
                                        if not api_call_task.done() and elapsed_hb >= outer_keep_alive_interval:
                                            elapsed_hb = 0.0
                                            yield _make_keepalive_chunk()
                                    try:
                                        raw_gemini_response = await api_call_task
                                        sampler.add(extract_gemini_chunk_debug_dict(raw_gemini_response))
                                        break
                                    except Exception as e_pin:
                                        _stripped_tk_fake = _strip_unsupported_thinking_config(unary_cfg, e_pin)
                                        if _stripped_tk_fake is not None:
                                            print(f"⚠️ [思考参数兼容] 模型 {model_to_call} 不支持当前思考参数，已自动降档或剥离并重试。")
                                            unary_cfg = _stripped_tk_fake
                                            continue
                                        rot_spec = _try_rotate_dead_pin_location(
                                            active_express_loc, e_pin, ctx, target["key_record"], target["label"]
                                        )
                                        if rot_spec is not None:
                                            current_client = rot_spec["client"]
                                            model_to_call = rot_spec["model_to_call"]
                                            active_express_loc = rot_spec["effective_location"]
                                            fallback_model = rot_spec["fallback_model"]
                                            fallback_client_factory = rot_spec["fallback_client_factory"]
                                            _note_target_meta(target, location_override=active_express_loc)
                                            continue
                                        if (
                                            not bare_fallback_done
                                            and fallback_model
                                            and model_to_call != fallback_model
                                            and is_location_pin_failure(e_pin)
                                        ):
                                            bare_fallback_done = True
                                            _, pin_msg = extract_upstream_error(e_pin)
                                            print(f"↩️ [上游端点回退] [{target['label']}] 钉定路径 {model_to_call} 失败（{pin_msg[:600]}），"
                                                  f"立即退回默认路由 {fallback_model} 重试一次。")
                                            model_to_call = fallback_model
                                            current_client = fallback_client_factory()
                                            continue
                                        raise
                                fake_unary_elapsed = max(0.0, time.monotonic() - fake_call_t0)

                                if hasattr(raw_gemini_response, "prompt_feedback") and \
                                   hasattr(raw_gemini_response.prompt_feedback, "block_reason") and \
                                   raw_gemini_response.prompt_feedback.block_reason:
                                    print(f"🔎 [Express 诊断] 模型={model_to_call} 触发拦截。原始响应样本：\n{sampler.dump()}")
                                    raise ValueError(_describe_empty_gemini_response(raw_gemini_response, model_to_call))

                                if not is_gemini_response_valid(
                                    raw_gemini_response,
                                    synthetic_tool_name=synth_tool_name,
                                    prefill_text=prefill_text,
                                ):
                                    print(f"🔎 [Express 诊断] 模型={model_to_call} 空正文或无效响应。原始响应样本：\n{sampler.dump()}")
                                    err_v = ValueError(_describe_empty_gemini_response(raw_gemini_response, model_to_call))
                                    if _is_max_tokens_finish(raw_gemini_response) and not thinking_cutoff_rewritten:
                                        thinking_cutoff_rewritten = True
                                        err_v.is_retryable = True
                                        print(f"🩹 [思考超限自愈] 模型 {model_to_call} 假流式仅输出思考即耗尽 max_tokens（0 字正文），将自动追加精简思考提示重写一次。")
                                    elif synth_tool_name:
                                        err_v.is_retryable = True
                                        if not sandbox_downgraded and is_malformed_tool_finish(raw_gemini_response):
                                            sandbox_downgraded = True
                                            print(f"🩹 [抗截断自愈] 模型 {model_to_call} 假流式触发工具解码异常，后续重试已自动剥离 compose_reply 切换为原生模式。")
                                    raise err_v

                                openai_response_dict = convert_to_openai_format(
                                    raw_gemini_response,
                                    exp_req_obj.model,
                                    synthetic_tool_name=synth_tool_name,
                                    prefill_text=prefill_text,
                                    allow_text_sig_cache=(not bool(synth_tool_name) and not sandbox_downgraded),
                                )
                                _ch0 = (openai_response_dict.get("choices") or [{}])[0]
                                _msg0 = _ch0.get("message") or {}
                                _raw_gen_chars = len(_msg0.get("content") or "")
                                usage_info = _record_usage(raw_gemini_response, visible_chars=_raw_gen_chars)
                                if usage_info["prompt_tokens"] or usage_info["completion_tokens"]:
                                    openai_response_dict["usage"] = _build_openai_usage_dict(
                                        usage_info["prompt_tokens"],
                                        usage_info["completion_tokens"],
                                        usage_info["total_tokens"],
                                        cached_tk=usage_info.get("cached_tokens", 0),
                                        thoughts_tk=usage_info["thoughts_tokens"],
                                        initial_prompt_tk=usage_info.get("initial_prompt_tokens", 0),
                                    )
                                _prepend_prefill(openai_response_dict, prefill_text)

                                _fin0 = _ch0.get("finish_reason") or "stop"
                                _has_tc0 = bool(_msg0.get("tool_calls"))
                                _out_c0 = len(_msg0.get("content") or "")

                                async for chunk_sse in _chunk_openai_response_dict_for_sse(
                                    openai_response_dict=openai_response_dict,
                                    include_usage=wants_usage(exp_req_obj),
                                ):
                                    has_yielded_output = True
                                    any_output_yielded = True
                                    yield chunk_sse
                                if app_state.get_setting("debug_outbound", False):
                                    print(f"🔎 [Express 响应原始结构] {sampler.dump()}")
                                _raw_fr0 = ""
                                _cands0 = getattr(raw_gemini_response, "candidates", None) or []
                                if _cands0 and getattr(_cands0[0], "finish_reason", None) is not None:
                                    _fv0 = _cands0[0].finish_reason
                                    _raw_fr0 = str(getattr(_fv0, "name", _fv0) or "").strip().upper()
                                tracker.finalize_success(
                                    target,
                                    is_cookie=False,
                                    ttft=None,
                                    gen_time=fake_unary_elapsed,
                                    finish_reason=_fin0,
                                    raw_finish_reason=_raw_fr0,
                                    has_tool_calls=_has_tc0,
                                    has_usage=bool(usage_info["prompt_tokens"] or usage_info["completion_tokens"]),
                                    p_tk=usage_info["prompt_tokens"],
                                    cached_tk=usage_info.get("cached_tokens", 0),
                                    th_tk=usage_info["thoughts_tokens"],
                                    out_tk=usage_info["output_tokens"],
                                    out_chars=_out_c0,
                                )
                                print(f"✅ [Express] {request_obj.model} | 假流式传输完成")
                                return

                            except _ManualRetryError:
                                await _cancel_task()
                                manual_retries += 1
                                stats.add_retry()
                                tracker.note_manual_retry(target)
                                print(f"🔄 [手动重发] 假流式已取消当前卡顿任务，保持前端不断连并立即换钥重发（第 {manual_retries} 次）。")
                                yield _make_keepalive_chunk()
                                if manual_retries <= max_manual_retries:
                                    continue
                                attempt_failed = True
                                err_code, err_formatted = 499, "手动重发次数已达上限。"
                            except asyncio.CancelledError:
                                await _cancel_task()
                                tracker.finalize_cancelled(partial_output=any_output_yielded)
                                raise
                            except Exception as e_fake:
                                attempt_failed = True
                                err_code, err_formatted = extract_upstream_error(e_fake)
                                err_retry_after = extract_retry_after_seconds(e_fake, err_formatted)
                                is_auth_or_billing = is_express_auth_or_billing_error(e_fake, err_code)
                                is_retryable = is_retryable_exception(e_fake)

                        else:
                            # Express 真流式
                            response_id_for_stream = make_bad_woman_response_id(
                                "chatcmpl-realstream", sandbox_enabled=bool(synth_tool_name)
                            )
                            stream_start_ts = time.time()
                            sampler = _RawSampler()
                            tool_indexer: Optional[ToolCallIndexer] = None
                            deduper: Optional[PrefillDeduper] = None
                            prefill_emitted: bool = not bool(prefill_text)
                            emitted_finish_reason: bool = False
                            try:
                                active_stream_cfg = gen_config_dict
                                bare_stream_fallback_done = False
                                max_stream_pin_tries = min(len(location_sequence) + 3, 10) if location_rotation_active else 4
                                for _pin_try in range(max_stream_pin_tries):
                                    stream_gen_obj = None
                                    received_any_stream_chunk = False
                                    suppress_dup_reasoning = emitted_reasoning_any
                                    try:
                                        stream_attempt_t0 = time.monotonic()
                                        first_tok_mono: Optional[float] = None
                                        first_body_mono: Optional[float] = None
                                        last_body_mono: Optional[float] = None
                                        body_chunk_count = 0
                                        first_body_chars = 0
                                        saw_thought_stream = False
                                        stream_gen_obj = await _await_or_abort(
                                            current_client.aio.models.generate_content_stream(
                                                model=model_to_call,
                                                contents=actual_prompt,
                                                config=active_stream_cfg,
                                            )
                                        )
                                        tool_indexer = ToolCallIndexer(
                                            synthetic_tool_name=synth_tool_name,
                                            prefill_text=prefill_text,
                                        )
                                        deduper = PrefillDeduper(prefill_text) if (prefill_text and (exp_req_obj.n or 1) == 1) else None
                                        prefill_emitted = not bool(prefill_text)
                                        emitted_finish_reason = False
                                        saw_upstream_finish_reason = False
                                        raw_upstream_finish_reason = ""
                                        silent_eof_warning = False
                                        last_finish_reason_str = "stop"
                                        last_stream_chunk_obj = None
                                        raw_p_max, raw_th_max, raw_out_max, raw_tool_p_max, raw_tot_max, raw_cached_max = 0, 0, 0, 0, 0, 0
                                        raw_initial_p = 0
                                        raw_first_hop_cached = 0

                                        stream_iter = stream_gen_obj.__aiter__()
                                        while True:
                                            try:
                                                chunk_item_call = await _await_or_abort(
                                                    stream_iter.__anext__(),
                                                    allow_retry=(not has_yielded_visible_body),
                                                )
                                            except StopAsyncIteration:
                                                break
                                            if abort_evt.is_set() or tracker.is_live_aborted():
                                                raise _ConsoleAbortError()
                                            received_any_stream_chunk = True
                                            last_stream_chunk_obj = chunk_item_call
                                            for _cand_fr_chk in (getattr(chunk_item_call, "candidates", None) or []):
                                                _fr_val = getattr(_cand_fr_chk, "finish_reason", None)
                                                if _fr_val is not None:
                                                    _fr_nm = str(getattr(_fr_val, "name", _fr_val) or "").strip().upper()
                                                    if _fr_nm and not _fr_nm.endswith("UNSPECIFIED"):
                                                        raw_upstream_finish_reason = _fr_nm
                                                        if _fr_nm != "CONTINUATION":
                                                            saw_upstream_finish_reason = True
                                                        break
                                            _has_m_tok, _has_m_th = _chunk_has_model_token(
                                                chunk_item_call, include_thoughts=tracker.include_thoughts
                                            )
                                            if _has_m_tok and first_tok_mono is None:
                                                first_tok_mono = time.monotonic()
                                            if _has_m_th:
                                                saw_thought_stream = True
                                            sampler.add(extract_gemini_chunk_debug_dict(chunk_item_call))
                                            if getattr(chunk_item_call, "usage_metadata", None):
                                                _up, _uth, _uout, _utp, _utot = _extract_raw_usage_fields(chunk_item_call)
                                                _uinit = _extract_initial_prompt_tokens(chunk_item_call)
                                                if _uinit > 0 and (raw_initial_p == 0 or _uinit < raw_initial_p):
                                                    raw_initial_p = _uinit
                                                if _up > raw_p_max:
                                                    raw_p_max = _up
                                                if _uth > raw_th_max:
                                                    raw_th_max = _uth
                                                if _uout > raw_out_max:
                                                    raw_out_max = _uout
                                                if _utp > raw_tool_p_max:
                                                    raw_tool_p_max = _utp
                                                if _utot > raw_tot_max:
                                                    raw_tot_max = _utot
                                                _ucached = _extract_cached_tokens(chunk_item_call)
                                                if _ucached > raw_cached_max:
                                                    raw_cached_max = _ucached
                                                if _up > 0 and (raw_initial_p == 0 or _up == raw_initial_p) and _ucached > raw_first_hop_cached:
                                                    raw_first_hop_cached = _ucached

                                            pf = getattr(chunk_item_call, "prompt_feedback", None)
                                            if pf and getattr(pf, "block_reason", None) and not has_yielded_visible_body:
                                                print(f"🔎 [Express 诊断] 模型={model_to_call} 触发拦截。原始响应样本：\n{sampler.dump()}")
                                                raise ValueError(_describe_empty_gemini_response(chunk_item_call, model_to_call))

                                            # 若尚未向客户端产出任何可见正文，但合成工具首帧/思考后立即撞上 MALFORMED_FUNCTION_CALL：
                                            # 拦截 premature finish 帧，0 等待就地剥离 compose_reply 无感回退原生流式！
                                            if (
                                                synth_tool_name
                                                and not sandbox_downgraded
                                                and not has_yielded_visible_body
                                                and not tool_indexer.has_received_synthetic_text(0)
                                                and is_malformed_tool_finish(chunk_item_call)
                                            ):
                                                _cand_chk = (getattr(chunk_item_call, "candidates", None) or [None])[0]
                                                _parts_chk = getattr(getattr(_cand_chk, "content", None), "parts", None) or []
                                                _has_inline_body = any(
                                                    (getattr(p, "function_call", None) is not None and (
                                                        getattr(p.function_call, "args", None) or getattr(p.function_call, "partial_args", None)
                                                    ))
                                                    or (not getattr(p, "thought", None) and getattr(p, "text", None))
                                                    for p in _parts_chk
                                                )
                                                if not _has_inline_body:
                                                    raise _MalformedSandboxFallback()

                                            num_candidates = len(chunk_item_call.candidates) if getattr(chunk_item_call, "candidates", None) else 1
                                            for ci in range(num_candidates):
                                                sse_chunk = convert_chunk_to_openai(
                                                    chunk_item_call, exp_req_obj.model, response_id_for_stream, ci,
                                                    indexer=tool_indexer,
                                                )
                                                if not has_yielded_visible_body and '"finish_reason": "content_filter"' in sse_chunk:
                                                    print(f"🔎 [Express 诊断] 模型={model_to_call} 触发安全过滤。原始响应样本：\n{sampler.dump()}")
                                                    raise ValueError(_describe_empty_gemini_response(chunk_item_call, model_to_call))

                                                if suppress_dup_reasoning:
                                                    sse_chunk = _strip_sse_reasoning_chunk(sse_chunk)
                                                    if sse_chunk is None:
                                                        continue

                                                if deduper is not None:
                                                    sse_chunk = _dedup_sse_chunk_content(sse_chunk, deduper)
                                                    if sse_chunk is None:
                                                        continue

                                                has_vis_in_chunk = _sse_chunk_has_visible_body(sse_chunk)
                                                has_th_in_chunk = ('"reasoning_content":' in sse_chunk)
                                                is_real_chunk = has_vis_in_chunk or has_th_in_chunk
                                                if is_real_chunk and not has_yielded_output:
                                                    has_yielded_output = True
                                                    any_output_yielded = True
                                                    print(f"⚡ [Express] {request_obj.model} | 连接建立，正在实时流式输出...")
                                                elif not has_yielded_output:
                                                    continue

                                                if has_th_in_chunk:
                                                    emitted_reasoning_any = True
                                                    tracker.note_live_phase("thinking", add_thought_chars=max(1, len(sse_chunk) // 6))
                                                if has_vis_in_chunk:
                                                    has_yielded_visible_body = True
                                                    _now_b_mono = time.monotonic()
                                                    _vis_c_len = _extract_sse_body_char_count(sse_chunk)
                                                    if first_body_mono is None:
                                                        first_body_mono = _now_b_mono
                                                        first_body_chars = _vis_c_len
                                                    last_body_mono = _now_b_mono
                                                    if _vis_c_len > 0:
                                                        body_chunk_count += 1
                                                    tracker.note_live_phase("streaming", add_chars=_vis_c_len)

                                                if not prefill_emitted and '"content":' in sse_chunk and '"content": ""' not in sse_chunk and '"content": null' not in sse_chunk:
                                                    prefill_emitted = True
                                                    _pf = {
                                                        "id": response_id_for_stream,
                                                        "object": "chat.completion.chunk",
                                                        "created": int(time.time()),
                                                        "model": exp_req_obj.model,
                                                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": prefill_text}, "finish_reason": None}],
                                                    }
                                                    yield f"data: {json.dumps(_pf, ensure_ascii=False)}\n\n"
                                                if '"finish_reason": null' not in sse_chunk and '"finish_reason":' in sse_chunk:
                                                    emitted_finish_reason = True
                                                    if '"finish_reason": "length"' in sse_chunk:
                                                        last_finish_reason_str = "length"
                                                    elif '"finish_reason": "tool_calls"' in sse_chunk:
                                                        last_finish_reason_str = "tool_calls"
                                                yield sse_chunk
                                            if tool_indexer.has_synthetic_halted(0):
                                                _h_reason = tool_indexer.synthetic_halt_reason(0) or "闭合溢出"
                                                print(f"🛑 [抗截断保护] 检测到 {model_to_call} 触发熔断（{_h_reason}），已平滑切除并立即断开上游流。")
                                                last_finish_reason_str = "tool_calls" if tool_indexer.has_tool_calls(0) else "stop"
                                                break

                                        stream_eof_mono = time.monotonic()
                                        had_unclosed_synth_at_eof = tool_indexer.has_unclosed_synthetic(0)
                                        rem_calls = tool_indexer.flush_function_calls(0)
                                        rem_synth_parts = []
                                        _tail_synth = tool_indexer.flush_synthetic_tail(0)
                                        _tail_sig = tool_indexer.pop_synth_signature(0)
                                        if _tail_synth or _tail_sig:
                                            from message_processing import ordinary_part_metadata as _ord_meta_fn
                                            tool_indexer.record_ordinary_part(0, _ord_meta_fn("text", _tail_synth, _tail_sig))
                                        if _tail_synth:
                                            rem_synth_parts.append(_tail_synth)
                                        rem_tool_deltas = []
                                        for c_item in rem_calls:
                                            if synth_tool_name and c_item.get("name") == synth_tool_name:
                                                _extra_synth = extract_synthetic_content(
                                                    c_item.get("args"),
                                                    emit_tool_name=synth_tool_name,
                                                    prefill_text=prefill_text,
                                                )
                                                if _extra_synth:
                                                    from message_processing import ordinary_part_metadata as _ord_meta_fn
                                                    tool_indexer.record_ordinary_part(
                                                        0, _ord_meta_fn("text", _extra_synth, c_item.get("thought_signature"))
                                                    )
                                                    rem_synth_parts.append(_extra_synth)
                                            else:
                                                tc_idx = tool_indexer.next_index(0)
                                                rem_tool_deltas.append(
                                                    _format_assembled_tool_call(c_item, tc_idx, indexer=tool_indexer, candidate_index=0)
                                                )
                                        rem_synth = "".join(rem_synth_parts)
                                        if rem_synth or _tail_sig:
                                            if rem_synth and deduper is not None:
                                                rem_synth = deduper.feed(rem_synth)
                                            if rem_synth or _tail_sig:
                                                if rem_synth:
                                                    has_yielded_visible_body = True
                                                    if first_body_mono is None:
                                                        first_body_mono = stream_eof_mono
                                                        first_body_chars = len(rem_synth)
                                                    last_body_mono = stream_eof_mono
                                                    body_chunk_count += 1
                                                    if not has_yielded_output:
                                                        has_yielded_output = True
                                                        any_output_yielded = True
                                                        print(f"⚡ [Express] {request_obj.model} | 连接建立，正在实时流式输出...")
                                                if rem_synth and not prefill_emitted:
                                                    prefill_emitted = True
                                                    _pf = {
                                                        "id": response_id_for_stream,
                                                        "object": "chat.completion.chunk",
                                                        "created": int(time.time()),
                                                        "model": exp_req_obj.model,
                                                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": prefill_text}, "finish_reason": None}],
                                                    }
                                                    yield f"data: {json.dumps(_pf, ensure_ascii=False)}\n\n"
                                                _rem_delta: Dict[str, Any] = {}
                                                if rem_synth:
                                                    _rem_delta["content"] = rem_synth
                                                if _rem_delta and has_yielded_output:
                                                    _rem_chunk = {
                                                        "id": response_id_for_stream,
                                                        "object": "chat.completion.chunk",
                                                        "created": int(time.time()),
                                                        "model": exp_req_obj.model,
                                                        "choices": [{"index": 0, "delta": _rem_delta, "finish_reason": None}],
                                                    }
                                                    yield f"data: {json.dumps(_rem_chunk, ensure_ascii=False)}\n\n"

                                        if deduper is not None and not deduper.done:
                                            tail = deduper.flush()
                                            if tail:
                                                has_yielded_visible_body = True
                                                if first_body_mono is None:
                                                    first_body_mono = stream_eof_mono
                                                    first_body_chars = len(tail)
                                                last_body_mono = stream_eof_mono
                                                body_chunk_count += 1
                                                if not has_yielded_output:
                                                    has_yielded_output = True
                                                    any_output_yielded = True
                                                    print(f"⚡ [Express] {request_obj.model} | 连接建立，正在实时流式输出...")
                                                if not prefill_emitted:
                                                    prefill_emitted = True
                                                    _pf = {
                                                        "id": response_id_for_stream,
                                                        "object": "chat.completion.chunk",
                                                        "created": int(time.time()),
                                                        "model": exp_req_obj.model,
                                                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": prefill_text}, "finish_reason": None}],
                                                    }
                                                    yield f"data: {json.dumps(_pf, ensure_ascii=False)}\n\n"
                                                _tail = {
                                                    "id": response_id_for_stream,
                                                    "object": "chat.completion.chunk",
                                                    "created": int(time.time()),
                                                    "model": exp_req_obj.model,
                                                    "choices": [{"index": 0, "delta": {"content": tail}, "finish_reason": None}],
                                                }
                                                yield f"data: {json.dumps(_tail, ensure_ascii=False)}\n\n"

                                        if rem_tool_deltas:
                                            has_yielded_visible_body = True
                                            if first_body_mono is None:
                                                first_body_mono = stream_eof_mono
                                            last_body_mono = stream_eof_mono
                                            body_chunk_count += 1
                                            first_flush_tc = not has_yielded_output
                                            if not has_yielded_output:
                                                has_yielded_output = True
                                                any_output_yielded = True
                                                print(f"⚡ [Express] {request_obj.model} | 连接建立，正在实时流式输出...")
                                            delta_tc: Dict[str, Any] = {"tool_calls": rem_tool_deltas, "content": None}
                                            if first_flush_tc:
                                                delta_tc["role"] = "assistant"
                                            _g_tc = tool_indexer.build_google_extra(0)
                                            if _g_tc:
                                                delta_tc["extra_content"] = {"google": _g_tc}
                                                tool_indexer.mark_extra_emitted(0)
                                            _eof_tc_chunk = {
                                                "id": response_id_for_stream,
                                                "object": "chat.completion.chunk",
                                                "created": int(time.time()),
                                                "model": exp_req_obj.model,
                                                "choices": [{"index": 0, "delta": delta_tc, "finish_reason": None}],
                                            }
                                            yield f"data: {json.dumps(_eof_tc_chunk, ensure_ascii=False)}\n\n"

                                        # 真流式全量空正文拦截：严格检查 has_yielded_visible_body（即使前面已吐出过 reasoning_content 思考块，只要可见正文/工具为 0 字，绝不当成成功结束！）
                                        if not has_yielded_visible_body:
                                            if raw_upstream_finish_reason == "MAX_TOKENS" and not thinking_cutoff_rewritten:
                                                thinking_cutoff_rewritten = True
                                                actual_prompt = _with_brief_reasoning_nudge(actual_prompt)
                                                print(
                                                    f"🩹 [思考超限自愈] 模型 {model_to_call} 真流式仅输出思考即耗尽 max_tokens（0 字正文），"
                                                    "0 等待追加精简思考提示并自动重写一次..."
                                                )
                                                continue
                                            if synth_tool_name and not sandbox_downgraded:
                                                raise _MalformedSandboxFallback()
                                            print(f"🔎 [Express 诊断] 模型={model_to_call} 真流式未产出任何可见正文。原始响应样本：\n{sampler.dump()}")
                                            desc_empty = _describe_empty_gemini_response(last_stream_chunk_obj, model_to_call)
                                            err_empty_stream = ValueError(desc_empty)
                                            if synth_tool_name:
                                                err_empty_stream.is_retryable = True
                                            raise err_empty_stream

                                        if has_yielded_output and not emitted_finish_reason:
                                            if tool_indexer.has_tool_calls(0):
                                                _fin_reason = "tool_calls"
                                            elif raw_upstream_finish_reason == "CONTINUATION":
                                                _fin_reason = "length"
                                            else:
                                                _fin_reason = "stop"
                                            if not saw_upstream_finish_reason and had_unclosed_synth_at_eof and not tool_indexer.has_synthetic_halted(0):
                                                silent_eof_warning = True
                                            last_finish_reason_str = _fin_reason
                                            _fin_delta_eof: Dict[str, Any] = {}
                                            if not tool_indexer.has_emitted_extra(0):
                                                _g_eof = tool_indexer.build_google_extra(0)
                                                if _g_eof:
                                                    _fin_delta_eof["extra_content"] = {"google": _g_eof}
                                                    tool_indexer.mark_extra_emitted(0)
                                            _fin_chunk = {
                                                "id": response_id_for_stream,
                                                "object": "chat.completion.chunk",
                                                "created": int(time.time()),
                                                "model": exp_req_obj.model,
                                                "choices": [{"index": 0, "delta": _fin_delta_eof, "finish_reason": _fin_reason}],
                                            }
                                            yield f"data: {json.dumps(_fin_chunk, ensure_ascii=False)}\n\n"
                                        elif has_yielded_output and not tool_indexer.has_emitted_extra(0):
                                            _g_late = tool_indexer.build_google_extra(0)
                                            if _g_late.get("thought_signature"):
                                                tool_indexer.mark_extra_emitted(0)
                                                _sig_chunk = {
                                                    "id": response_id_for_stream,
                                                    "object": "chat.completion.chunk",
                                                    "created": int(time.time()),
                                                    "model": exp_req_obj.model,
                                                    "choices": [{"index": 0, "delta": {"extra_content": {"google": _g_late}}, "finish_reason": None}],
                                                }
                                                yield f"data: {json.dumps(_sig_chunk, ensure_ascii=False)}\n\n"

                                        _ord_items, _ = tool_indexer.topology(0)
                                        _gen_only_text = "".join(
                                            (it.get("text") or "") for it in _ord_items if it.get("kind") == "text"
                                        )
                                        _gen_only_chars = len(_gen_only_text)
                                        _stream_chars = (len(prefill_text) if prefill_text else 0) + _gen_only_chars

                                        if (
                                            not synth_tool_name
                                            and not sandbox_downgraded
                                            and not tool_indexer.has_synthetic_hit(0)
                                            and not prefill_text
                                            and last_finish_reason_str == "stop"
                                            and not silent_eof_warning
                                            and not tool_indexer.has_tool_calls(0)
                                            and not tool_indexer._pending_images.get(0)
                                            and "data:image/" not in _gen_only_text
                                        ):
                                            _g_cache = tool_indexer.build_google_extra(0)
                                            _c_sig = _g_cache.get("thought_signature")
                                            _c_part = _g_cache.get("thought_signature_part") or "text"
                                            if _c_sig and _c_part in ("text", "signature_only"):
                                                text_signature_store.put(exp_req_obj.model, _gen_only_text, _c_sig, _c_part)

                                        final_p_tk, final_th_tk, final_out_tk, final_t_tk = _reconcile_usage_counts(
                                            raw_p_max,
                                            raw_th_max,
                                            raw_out_max,
                                            raw_tool_p_max,
                                            raw_tot_max,
                                            visible_chars=_gen_only_chars,
                                        )
                                        final_comp_tk = final_th_tk + final_out_tk
                                        final_cached_tk = min(final_p_tk, raw_cached_max) if final_p_tk > 0 else raw_cached_max
                                        if final_p_tk > 0 or final_comp_tk > 0:
                                            stats.add_tokens(final_p_tk, final_comp_tk, cached_tokens=final_cached_tk)
                                            _s_notes = []
                                            if 0 < raw_initial_p < final_p_tk:
                                                _s_notes.append(f"真实上下文: {raw_initial_p} · Long Decode 分段计费")
                                            if final_cached_tk > 0:
                                                _s_notes.append(f"缓存命中: {final_cached_tk}")
                                            _c_note = f" ({', '.join(_s_notes)})" if _s_notes else ""
                                            print(f"💰 [算力消耗统计] 输入: {final_p_tk}{_c_note} | 思考: {final_th_tk} | 正文: {final_out_tk} | 总计: {final_t_tk} Tokens")
                                        else:
                                            stats.add_success()

                                        if wants_usage(exp_req_obj):
                                            _u_dict = _build_openai_usage_dict(
                                                final_p_tk,
                                                final_comp_tk,
                                                final_t_tk,
                                                cached_tk=final_cached_tk,
                                                thoughts_tk=final_th_tk,
                                                initial_prompt_tk=raw_initial_p,
                                                initial_cached_tk=(raw_first_hop_cached if 0 < raw_initial_p < final_p_tk else None),
                                            )
                                            yield make_usage_chunk(response_id_for_stream, exp_req_obj.model, _u_dict)

                                        yield "data: [DONE]\n\n"
                                        elapsed = time.time() - stream_start_ts
                                        if app_state.get_setting("debug_outbound", False):
                                            print(f"🔎 [Express 尾包原始结构] {sampler.dump()}")
                                        _s_ttft = max(0.0, first_tok_mono - stream_attempt_t0) if first_tok_mono is not None else None
                                        _s_gen = (
                                            max(0.0, stream_eof_mono - first_tok_mono)
                                            if first_tok_mono is not None
                                            else max(0.0, stream_eof_mono - stream_attempt_t0)
                                        )
                                        _s_body_ttft = (
                                            max(0.0, first_body_mono - stream_attempt_t0)
                                            if first_body_mono is not None
                                            else None
                                        )
                                        _s_body_span = (
                                            max(0.0, (last_body_mono or stream_eof_mono) - first_body_mono)
                                            if first_body_mono is not None
                                            else 0.0
                                        )
                                        tracker.finalize_success(
                                            target,
                                            is_cookie=False,
                                            ttft=_s_ttft,
                                            gen_time=_s_gen,
                                            first_body_ttft=_s_body_ttft,
                                            body_stream_time=_s_body_span,
                                            body_chunk_count=body_chunk_count,
                                            first_body_chars=first_body_chars,
                                            saw_thought_stream=saw_thought_stream,
                                            finish_reason=("tool_calls" if tool_indexer.has_tool_calls(0) else last_finish_reason_str),
                                            raw_finish_reason=raw_upstream_finish_reason,
                                            has_tool_calls=tool_indexer.has_tool_calls(0),
                                            has_usage=bool(final_p_tk > 0 or final_comp_tk > 0),
                                            p_tk=final_p_tk,
                                            cached_tk=final_cached_tk,
                                            th_tk=final_th_tk,
                                            out_tk=final_out_tk,
                                            out_chars=_stream_chars,
                                        )
                                        if tool_indexer.has_synthetic_halted(0):
                                            _h_fin = tool_indexer.synthetic_halt_reason(0) or "闭合溢出"
                                            print(f"⚠️ [Express] {request_obj.model} | 抗截断保护提前收口（{_h_fin}）| 耗时 {elapsed:.1f}s")
                                        elif silent_eof_warning:
                                            print(f"⚠️ [Express] {request_obj.model} | 上游静默断流（未收到 finish_reason 且 compose_reply 未闭合）| 耗时 {elapsed:.1f}s")
                                        elif last_finish_reason_str == "length":
                                            _raw_fr_note = f"上游={raw_upstream_finish_reason}" if raw_upstream_finish_reason else "上游=length"
                                            print(f"⚠️ [Express] {request_obj.model} | 流式传输中断（{_raw_fr_note}）| 耗时 {elapsed:.1f}s")
                                        else:
                                            print(f"✅ [Express] {request_obj.model} | 流式传输顺利完毕 | 耗时 {elapsed:.1f}s")
                                        return
                                    except _MalformedSandboxFallback:
                                        sandbox_downgraded = True
                                        ctx_fb, prompt_fb, _ = await _get_express_ctx(no_sandbox=True)
                                        if ctx_fb is not None and prompt_fb is not None:
                                            actual_prompt = prompt_fb
                                            gen_config_dict = ctx_fb["gen_config_dict"]
                                            active_stream_cfg = gen_config_dict
                                            prefill_text = ctx_fb["prefill_text"]
                                            exp_req_obj = ctx_fb["request_obj"]
                                            synth_tool_name = ""
                                            print(
                                                f"🩹 [抗截断自愈] 模型 {model_to_call} 在未产出可见正文前触发工具解码异常，"
                                                "0 等待剥离 compose_reply 无感回退原生流式重连..."
                                            )
                                            continue
                                        raise ValueError(_describe_empty_gemini_response(last_stream_chunk_obj, model_to_call))
                                    except Exception as e_pin_stream:
                                        _stripped_tk_s = (
                                            _strip_unsupported_thinking_config(active_stream_cfg, e_pin_stream)
                                            if (not has_yielded_visible_body and not received_any_stream_chunk)
                                            else None
                                        )
                                        if _stripped_tk_s is not None:
                                            print(f"⚠️ [思考参数兼容] 模型 {model_to_call} 不支持当前思考参数，已自动降档或剥离并重试。")
                                            active_stream_cfg = _stripped_tk_s
                                            continue
                                        _stripped_s_cfg = strip_stream_fc_args_from_config(active_stream_cfg)
                                        if (
                                            not has_yielded_visible_body
                                            and not received_any_stream_chunk
                                            and _stripped_s_cfg is not active_stream_cfg
                                            and is_stream_fc_args_unsupported_error(e_pin_stream)
                                        ):
                                            print(
                                                f"⚠️ [抗截断兼容] 模型 {model_to_call} 不支持 stream_function_call_arguments，"
                                                "已自动剥离分片参数标志并保持 compose_reply 重试。"
                                            )
                                            active_stream_cfg = _stripped_s_cfg
                                            continue
                                        if not has_yielded_visible_body:
                                            rot_s_spec = _try_rotate_dead_pin_location(
                                                active_express_loc, e_pin_stream, ctx, target["key_record"], target["label"]
                                            )
                                            if rot_s_spec is not None:
                                                current_client = rot_s_spec["client"]
                                                model_to_call = rot_s_spec["model_to_call"]
                                                active_express_loc = rot_s_spec["effective_location"]
                                                fallback_model = rot_s_spec["fallback_model"]
                                                fallback_client_factory = rot_s_spec["fallback_client_factory"]
                                                _note_target_meta(target, location_override=active_express_loc)
                                                continue
                                        if (
                                            not bare_stream_fallback_done
                                            and not has_yielded_visible_body
                                            and fallback_model
                                            and model_to_call != fallback_model
                                            and is_location_pin_failure(e_pin_stream)
                                        ):
                                            bare_stream_fallback_done = True
                                            _, pin_msg = extract_upstream_error(e_pin_stream)
                                            print(f"↩️ [上游端点回退] [{target['label']}] 钉定路径 {model_to_call} 失败（{pin_msg[:600]}），"
                                                  f"立即退回默认路由 {fallback_model} 重试一次。")
                                            model_to_call = fallback_model
                                            current_client = fallback_client_factory()
                                            continue
                                        raise
                                    finally:
                                        if stream_gen_obj is not None and hasattr(stream_gen_obj, "aclose"):
                                            try:
                                                await asyncio.wait_for(stream_gen_obj.aclose(), timeout=1.0)
                                            except Exception:
                                                pass
                            except _ManualRetryError:
                                manual_retries += 1
                                stats.add_retry()
                                tracker.note_manual_retry(target)
                                print(f"🔄 [手动重发] 已关闭 Express 卡顿连接（模型={model_to_call}），保持前端不断连并立即换钥重发（第 {manual_retries} 次）。")
                                yield _make_keepalive_chunk()
                                if manual_retries <= max_manual_retries:
                                    continue
                                attempt_failed = True
                                err_code, err_formatted = 499, "手动重发次数已达上限。"
                            except _ConsoleAbortError:
                                print(f"🛑 [实况中止] 控制台已立即断开模型 {model_to_call} 的真流式连接。")
                                _mark_console_abort_buf()
                                tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=True)
                                yield "data: [DONE]\n\n"
                                return
                            except asyncio.CancelledError:
                                print(f"ℹ️ [客户端断开] 真流式响应期间客户端已断开，模型 {model_to_call} 的请求已安全终止。")
                                tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=tracker.is_live_aborted())
                                raise
                            except Exception as e_stream_call:
                                err_code, err_formatted = extract_upstream_error(e_stream_call)
                                err_retry_after = extract_retry_after_seconds(e_stream_call, err_formatted)
                                if has_yielded_output:
                                    # 流式尾跳或中途异常中断前，强制冲刷滑动尾窗（96~640字）中已接收的状态栏文本与闭合标签，防止被静默活埋！
                                    if tool_indexer is not None:
                                        _salvage_parts: List[str] = []
                                        _s_tail = tool_indexer.flush_synthetic_tail(0)
                                        if _s_tail:
                                            _salvage_parts.append(_s_tail)
                                        for _sc in tool_indexer.flush_function_calls(0):
                                            if synth_tool_name and _sc.get("name") == synth_tool_name:
                                                _ex_s = extract_synthetic_content(
                                                    _sc.get("args"), emit_tool_name=synth_tool_name, prefill_text=prefill_text
                                                )
                                                if _ex_s:
                                                    _salvage_parts.append(_ex_s)
                                        _salvage_txt = "".join(_salvage_parts)
                                        if deduper is not None:
                                            if _salvage_txt:
                                                _salvage_txt = deduper.feed(_salvage_txt)
                                            if not deduper.done:
                                                _salvage_txt += deduper.flush()
                                        if _salvage_txt:
                                            if not prefill_emitted and prefill_text:
                                                prefill_emitted = True
                                                yield f"data: {json.dumps({'id': response_id_for_stream, 'object': 'chat.completion.chunk', 'created': int(time.time()), 'model': exp_req_obj.model, 'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': prefill_text}, 'finish_reason': None}]}, ensure_ascii=False)}\n\n"
                                            yield f"data: {json.dumps({'id': response_id_for_stream, 'object': 'chat.completion.chunk', 'created': int(time.time()), 'model': exp_req_obj.model, 'choices': [{'index': 0, 'delta': {'content': _salvage_txt}, 'finish_reason': None}]}, ensure_ascii=False)}\n\n"
                                            print(f"🛟 [尾窗抢救] 流式异常中断前已成功冲刷挽回滑动尾窗内剩余的 {len(_salvage_txt)} 字符。")
                                    if not emitted_finish_reason:
                                        yield f"data: {json.dumps({'id': response_id_for_stream, 'object': 'chat.completion.chunk', 'created': int(time.time()), 'model': exp_req_obj.model, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'length'}]}, ensure_ascii=False)}\n\n"
                                    stats.add_error()
                                    tracker.note_attempt_failure(target, err_code)
                                    tracker.finalize_error(err_code, f"流式传输中途中断：{err_formatted}")
                                    print(f"❌ [Express 流式中断报错] 凭证=[{target['label']}] | 模型={request_obj.model} | HTTP {err_code} | {err_formatted[:2000]}")
                                    yield "data: [DONE]\n\n"
                                    return
                                attempt_failed = True
                                is_auth_or_billing = is_express_auth_or_billing_error(e_stream_call, err_code)
                                is_retryable = is_retryable_exception(e_stream_call)

                    # ---------- 1B. 当前轮次使用 Studio Cookie 直连 ----------
                    else:
                        print(f"🚀 [上游请求] 正在使用 [{target['label']}] 调用模型 {request_obj.model}。")
                        cookie_iter = None
                        cookie_tel: Dict[str, Any] = {}
                        try:
                            cookie_resp = await _await_or_abort(
                                cookie_upstream.execute_once(
                                    request_obj, cookie_req, telemetry=cookie_tel
                                )
                            )
                            tracker.sync_from_cookie_telemetry(cookie_tel)
                            cookie_iter = cookie_resp.body_iterator
                            cookie_aiter = cookie_iter.__aiter__()
                            while True:
                                try:
                                    chunk_item = await _await_or_abort(
                                        cookie_aiter.__anext__(),
                                        allow_retry=(not has_yielded_output),
                                    )
                                except StopAsyncIteration:
                                    break
                                if abort_evt.is_set() or tracker.is_live_aborted():
                                    raise _ConsoleAbortError()
                                chunk_str = chunk_item.decode("utf-8", errors="replace") if isinstance(chunk_item, bytes) else str(chunk_item)
                                if chunk_str.strip().startswith("data:") and '"chatcmpl-keepalive"' not in chunk_str:
                                    has_yielded_output = True
                                    any_output_yielded = True
                                    if '"reasoning_content":' in chunk_str:
                                        tracker.note_live_phase("thinking", add_thought_chars=max(1, len(chunk_str) // 6))
                                    else:
                                        _ck_vis_len = _extract_sse_body_char_count(chunk_str)
                                        if _ck_vis_len > 0 or "data:image/" in chunk_str:
                                            tracker.note_live_phase("streaming", add_chars=_ck_vis_len)
                                yield chunk_str
                            tracker.sync_from_cookie_telemetry(cookie_tel)
                            if cookie_tel.get("cancelled"):
                                tracker.finalize_cancelled(partial_output=any_output_yielded)
                            elif cookie_tel.get("midstream_error"):
                                m_code = int(cookie_tel.get("error_code") or 502)
                                tracker.note_attempt_failure(target, m_code)
                                tracker.finalize_error(m_code, f"Studio 流式中途报错：{cookie_tel['midstream_error']}")
                            else:
                                tracker.finalize_success(
                                    target,
                                    is_cookie=True,
                                    ttft=cookie_tel.get("ttft"),
                                    gen_time=float(cookie_tel.get("gen_time") or 0.0),
                                    first_body_ttft=cookie_tel.get("first_body_ttft"),
                                    body_stream_time=float(cookie_tel.get("body_stream_time") or 0.0),
                                    body_chunk_count=int(cookie_tel.get("body_chunk_count") or 0),
                                    first_body_chars=int(cookie_tel.get("first_body_chars") or 0),
                                    saw_thought_stream=bool(cookie_tel.get("saw_thought_stream")),
                                    finish_reason=str(cookie_tel.get("finish_reason") or "stop"),
                                    raw_finish_reason=str(cookie_tel.get("raw_finish_reason") or ""),
                                    has_tool_calls=bool(cookie_tel.get("tool_calls")),
                                    has_usage=bool(cookie_tel.get("has_usage")),
                                    p_tk=int(cookie_tel.get("p_tk") or 0),
                                    cached_tk=int(cookie_tel.get("cached_tk") or 0),
                                    th_tk=int(cookie_tel.get("th_tk") or 0),
                                    out_tk=int(cookie_tel.get("out_tk") or 0),
                                    out_chars=int(cookie_tel.get("out_chars") or 0),
                                )
                            return
                        except _ManualRetryError:
                            manual_retries += 1
                            stats.add_retry()
                            tracker.note_manual_retry(target)
                            print(f"🔄 [手动重发] 已关闭 Cookie 卡顿连接（模型={request_obj.model}），保持前端不断连并立即重发（第 {manual_retries} 次）。")
                            yield _make_keepalive_chunk()
                            if manual_retries <= max_manual_retries:
                                continue
                            attempt_failed = True
                            err_code, err_formatted = 499, "手动重发次数已达上限。"
                        except _ConsoleAbortError:
                            print(f"🛑 [实况中止] 控制台已立即断开 Cookie 通道模型 {request_obj.model} 的流式连接。")
                            tracker.sync_from_cookie_telemetry(cookie_tel)
                            _mark_console_abort_buf()
                            tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=True)
                            yield "data: [DONE]\n\n"
                            return
                        except asyncio.CancelledError:
                            tracker.sync_from_cookie_telemetry(cookie_tel)
                            tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=tracker.is_live_aborted())
                            raise
                        except Exception as e_cookie:
                            tracker.sync_from_cookie_telemetry(cookie_tel)
                            err_code = getattr(e_cookie, "status_code", None) or getattr(e_cookie, "code", None) or 500
                            err_formatted = getattr(e_cookie, "message", None) or str(e_cookie)
                            err_retry_after = extract_retry_after_seconds(e_cookie, err_formatted)
                            if has_yielded_output:
                                stats.add_error()
                                tracker.note_attempt_failure(target, err_code)
                                tracker.finalize_error(err_code, f"Studio 流式中途报错：{err_formatted}")
                                print(f"❌ [Studio 流式中断报错] 凭证=[{target['label']}] | 模型={request_obj.model} | {err_formatted[:2000]}")
                                yield "data: [DONE]\n\n"
                                return
                            attempt_failed = True
                            is_auth_or_billing = bool(getattr(e_cookie, "is_auth_or_billing", False))
                            is_retryable = bool(getattr(e_cookie, "is_retryable", False))
                        finally:
                            if cookie_iter is not None and hasattr(cookie_iter, "aclose"):
                                try:
                                    await asyncio.wait_for(cookie_iter.aclose(), timeout=1.0)
                                except Exception:
                                    pass

                    # ---------- 1C. 统一处理流式首包前的失败与多凭证退避轮换 ----------
                    if attempt_failed:
                        if is_auth_or_billing:
                            dead_targets.add(target["id"])
                            tip = _emit_credential_invalid_warning(target, err_code, err_formatted)
                            if "【凭证更换提醒】" not in err_formatted:
                                err_formatted = err_formatted + tip

                        next_target = _peek_next_target()
                        can_retry = (
                            attempt < max_retries
                            and next_target is not None
                            and (is_retryable or is_auth_or_billing)
                        )
                        if can_retry:
                            if await _client_gone():
                                print(f"ℹ️ [客户端断开] 重试前检测到客户端已断开，停止调用模型 {request_obj.model}。")
                                tracker.finalize_cancelled(partial_output=False)
                                return
                            stats.add_retry()
                            wait_target = _compute_smart_retry_wait(
                                backoff_sec,
                                target,
                                next_target,
                                err_retry_after,
                                is_retryable_err=is_retryable,
                            )
                            tracker.note_attempt_failure(target, err_code, wait_sec=wait_target)
                            print(
                                f"⚠️ [自动重试] 流式模型={request_obj.model} | 凭证 [{target['label']}] 失败 (HTTP {err_code}) | "
                                f"第 {attempt + 1}/{max_retries} 次退避重试，等待 {wait_target}s 后将切换至 [{next_target['label']}] | "
                                f"原因: {err_formatted[:1500]}"
                            )
                            waited = 0.0
                            hb_acc = 0.0
                            hb_step_target = outer_keep_alive_interval if (fake_stream_on or is_image_request) else 3.0
                            manual_skip_wait = False
                            while waited < wait_target:
                                step = min(0.5, wait_target - waited)
                                sleep_sig = await _sleep_or_abort(step, allow_retry=True)
                                if sleep_sig == "retry":
                                    manual_skip_wait = True
                                    manual_retries += 1
                                    print(f"🔄 [手动重发] 已跳过剩余退避等待，立即换钥重新发起模型 {request_obj.model}。")
                                    yield _make_keepalive_chunk()
                                    break
                                aborted_now = (sleep_sig == "abort")
                                waited += step
                                hb_acc += step
                                if aborted_now or await _client_gone():
                                    is_console_ab = aborted_now or tracker.is_live_aborted()
                                    print(f"🛑 [{'实况中止' if is_console_ab else '客户端断开'}] 退避等待期间收到中止信号，停止重试模型 {request_obj.model}。")
                                    if is_console_ab:
                                        _mark_console_abort_buf()
                                    tracker.finalize_cancelled(partial_output=False, by_console=is_console_ab)
                                    if is_console_ab:
                                        yield "data: [DONE]\n\n"
                                    return
                                if hb_acc >= hb_step_target:
                                    hb_acc = 0.0
                                    yield _make_keepalive_chunk()
                            if not manual_skip_wait:
                                attempt += 1
                            continue

                        tracker.note_attempt_failure(target, err_code)
                        tracker.finalize_error(err_code, err_formatted)
                        _touch_meta(error_code=err_code, error_message=err_formatted[:2000], admin_error_message=err_formatted[:2000])
                        stats.add_error()
                        print(f"❌ [流式请求失败] 模型={request_obj.model} | 凭证=[{target['label']}] | HTTP {err_code} | {err_formatted[:2000]}")
                        err_resp = create_openai_error_response(err_code, err_formatted[:2000], "upstream_error")
                        yield f"data: {json.dumps(err_resp, ensure_ascii=False)}\n\n"
                        yield "data: [DONE]\n\n"
                        return
            finally:
                if not tracker.finalized:
                    tracker.finalize_cancelled(partial_output=any_output_yielded, by_console=tracker.is_live_aborted())
                tracker.finish_live()

        return StreamingResponse(_unified_stream_generator(), media_type="text/event-stream")

    # ============================================================
    # 分支二：非流式请求（支持多 Key 轮询与跨通道 Cookie 互备）
    # ============================================================
    last_err_code = 502
    last_err_formatted = f"模型 {request_obj.model} 上游未返回任何响应（重试已耗尽）。"
    ns_thinking_cutoff_rewritten = False

    try:
        attempt = 0
        manual_retries = 0
        max_manual_retries = 20
        while attempt <= max_retries:
            _consume_manual_retry()
            if await _client_gone():
                print(f"ℹ️ [客户端断开] 非流式请求前检测到客户端已断开，停止调用模型 {request_obj.model}。")
                tracker.finalize_cancelled(partial_output=False, by_console=tracker.is_live_aborted())
                return JSONResponse(
                    status_code=499,
                    content=create_openai_error_response(499, "客户端已断开连接，请求已取消。", "client_closed_request"),
                )

            target = _pick_next_target()
            if target is None:
                break

            tracker.note_attempt_start(target)
            _note_target_meta(target)
            err_code = 500
            err_formatted = ""
            err_retry_after: Optional[float] = None
            is_retryable = False
            is_auth_or_billing = False

            # ---------- 2A. 当前轮次使用 Express Key ----------
            if target["channel"] == "express":
                ctx, actual_prompt, _ = await _get_express_ctx(no_sandbox=sandbox_downgraded)
                active_express_loc = _current_express_location()
                spec = express_upstream.build_key_call_spec(
                    ctx, target["key_record"], location_override=active_express_loc
                )
                current_client = spec["client"]
                model_to_call = spec["model_to_call"]
                fallback_model = spec["fallback_model"]
                fallback_client_factory = spec["fallback_client_factory"]
                gen_config_dict = ctx["gen_config_dict"]
                prefill_text = ctx["prefill_text"]
                exp_req_obj = ctx["request_obj"]
                synth_tool_name = ctx.get("synthetic_tool_name", "")

                print(f"🚀 [上游请求] 正在使用 [{target['label']}] 调用 {model_to_call}（请求模型={request_obj.model}）。")

                try:
                    response_obj_call = None
                    sampler = _RawSampler()
                    unary_cfg = strip_stream_fc_args_from_config(gen_config_dict)
                    ns_call_t0 = time.monotonic()
                    bare_ns_fallback_done = False
                    max_ns_pin_tries = min(len(location_sequence) + 2, 9) if location_rotation_active else 3
                    for _pin_try in range(max_ns_pin_tries):
                        ns_call_t0 = time.monotonic()
                        call_task = asyncio.create_task(
                            current_client.aio.models.generate_content(
                                model=model_to_call,
                                contents=(_with_brief_reasoning_nudge(actual_prompt) if ns_thinking_cutoff_rewritten else actual_prompt),
                                config=unary_cfg,
                            )
                        )
                        try:
                            while not call_task.done():
                                step_sig = await _wait_task_step(call_task, 0.5, allow_retry=True)
                                if step_sig == "retry":
                                    call_task.cancel()
                                    try:
                                        await asyncio.wait_for(call_task, timeout=1.0)
                                    except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                                        pass
                                    raise _ManualRetryError()
                                aborted_now = (step_sig == "abort")
                                if call_task.done() and not aborted_now:
                                    break
                                if aborted_now or await _client_gone():
                                    is_console_ab = aborted_now or tracker.is_live_aborted()
                                    print(f"🛑 [{'实况中止' if is_console_ab else '客户端断开'}] 非流式等待期间收到中止信号，取消调用模型 {model_to_call}。")
                                    call_task.cancel()
                                    try:
                                        await asyncio.wait_for(call_task, timeout=1.0)
                                    except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                                        pass
                                    tracker.finalize_cancelled(partial_output=False, by_console=is_console_ab)
                                    return JSONResponse(
                                        status_code=499,
                                        content=create_openai_error_response(499, "控制台手动中止，请求已取消。" if is_console_ab else "客户端已断开连接，请求已取消。", "client_closed_request"),
                                    )
                            response_obj_call = await call_task
                            sampler.add(extract_gemini_chunk_debug_dict(response_obj_call))
                            break
                        except asyncio.CancelledError:
                            if not call_task.done():
                                call_task.cancel()
                            tracker.finalize_cancelled(partial_output=False)
                            raise
                        except Exception as e_pin_call:
                            _stripped_tk_ns = _strip_unsupported_thinking_config(unary_cfg, e_pin_call)
                            if _stripped_tk_ns is not None:
                                print(f"⚠️ [思考参数兼容] 模型 {model_to_call} 不支持当前思考参数，已自动降档或剥离并重试。")
                                unary_cfg = _stripped_tk_ns
                                continue
                            rot_ns_spec = _try_rotate_dead_pin_location(
                                active_express_loc, e_pin_call, ctx, target["key_record"], target["label"]
                            )
                            if rot_ns_spec is not None:
                                current_client = rot_ns_spec["client"]
                                model_to_call = rot_ns_spec["model_to_call"]
                                active_express_loc = rot_ns_spec["effective_location"]
                                fallback_model = rot_ns_spec["fallback_model"]
                                fallback_client_factory = rot_ns_spec["fallback_client_factory"]
                                _note_target_meta(target, location_override=active_express_loc)
                                continue
                            if (
                                not bare_ns_fallback_done
                                and fallback_model
                                and model_to_call != fallback_model
                                and is_location_pin_failure(e_pin_call)
                            ):
                                bare_ns_fallback_done = True
                                _, pin_msg = extract_upstream_error(e_pin_call)
                                print(f"↩️ [上游端点回退] [{target['label']}] 钉定路径 {model_to_call} 失败（{pin_msg[:600]}），"
                                      f"立即退回默认路由 {fallback_model} 重试一次。")
                                model_to_call = fallback_model
                                current_client = fallback_client_factory()
                                continue
                            raise
                    ns_unary_elapsed = max(0.0, time.monotonic() - ns_call_t0)

                    if hasattr(response_obj_call, "prompt_feedback") and \
                       hasattr(response_obj_call.prompt_feedback, "block_reason") and \
                       response_obj_call.prompt_feedback.block_reason:
                        print(f"🔎 [Express 诊断] 模型={model_to_call} 触发拦截。原始响应样本：\n{sampler.dump()}")
                        raise ValueError(_describe_empty_gemini_response(response_obj_call, model_to_call))

                    if not is_gemini_response_valid(
                        response_obj_call,
                        synthetic_tool_name=synth_tool_name,
                        prefill_text=prefill_text,
                    ):
                        print(f"🔎 [Express 诊断] 模型={model_to_call} 空正文或无效响应。原始响应样本：\n{sampler.dump()}")
                        err_v = ValueError(_describe_empty_gemini_response(response_obj_call, model_to_call))
                        if _is_max_tokens_finish(response_obj_call) and not ns_thinking_cutoff_rewritten:
                            ns_thinking_cutoff_rewritten = True
                            err_v.is_retryable = True
                            print(f"🩹 [思考超限自愈] 模型 {model_to_call} 非流式仅输出思考即耗尽 max_tokens（0 字正文），将自动追加精简思考提示重写一次。")
                        elif synth_tool_name:
                            err_v.is_retryable = True
                            if not sandbox_downgraded and is_malformed_tool_finish(response_obj_call):
                                sandbox_downgraded = True
                                print(f"🩹 [抗截断自愈] 模型 {model_to_call} 非流式触发工具解码异常，后续重试已自动剥离 compose_reply 切换为原生模式。")
                        raise err_v

                    openai_response_content = convert_to_openai_format(
                        response_obj_call,
                        exp_req_obj.model,
                        synthetic_tool_name=synth_tool_name,
                        prefill_text=prefill_text,
                        allow_text_sig_cache=(not bool(synth_tool_name) and not sandbox_downgraded),
                    )
                    _ns_ch0 = (openai_response_content.get("choices") or [{}])[0]
                    _ns_msg0 = _ns_ch0.get("message") or {}
                    _ns_raw_gen_chars = len(_ns_msg0.get("content") or "")
                    usage_info_ns = _record_usage(response_obj_call, visible_chars=_ns_raw_gen_chars)
                    if "usage" in openai_response_content:
                        openai_response_content["usage"] = _build_openai_usage_dict(
                            usage_info_ns["prompt_tokens"],
                            usage_info_ns["completion_tokens"],
                            usage_info_ns["total_tokens"],
                            cached_tk=usage_info_ns.get("cached_tokens", 0),
                            thoughts_tk=usage_info_ns["thoughts_tokens"],
                            initial_prompt_tk=usage_info_ns.get("initial_prompt_tokens", 0),
                        )
                    _prepend_prefill(openai_response_content, prefill_text)
                    if app_state.get_setting("debug_outbound", False):
                        print(f"🔎 [Express 响应原始结构] {sampler.dump()}")
                    _ns_fin0 = _ns_ch0.get("finish_reason") or "stop"
                    _ns_raw_fr0 = ""
                    _ns_cands0 = getattr(response_obj_call, "candidates", None) or []
                    if _ns_cands0 and getattr(_ns_cands0[0], "finish_reason", None) is not None:
                        _ns_fv0 = _ns_cands0[0].finish_reason
                        _ns_raw_fr0 = str(getattr(_ns_fv0, "name", _ns_fv0) or "").strip().upper()
                    tracker.finalize_success(
                        target,
                        is_cookie=False,
                        ttft=None,
                        gen_time=ns_unary_elapsed,
                        finish_reason=_ns_fin0,
                        raw_finish_reason=_ns_raw_fr0,
                        has_tool_calls=bool(_ns_msg0.get("tool_calls")),
                        has_usage=bool(usage_info_ns["prompt_tokens"] or usage_info_ns["completion_tokens"]),
                        p_tk=usage_info_ns["prompt_tokens"],
                        cached_tk=usage_info_ns.get("cached_tokens", 0),
                        th_tk=usage_info_ns["thoughts_tokens"],
                        out_tk=usage_info_ns["output_tokens"],
                        out_chars=len(_ns_msg0.get("content") or ""),
                    )
                    print(f"✅ [Express] {request_obj.model} | 非流式响应完成")
                    return JSONResponse(content=openai_response_content)

                except _ManualRetryError:
                    manual_retries += 1
                    stats.add_retry()
                    tracker.note_manual_retry(target)
                    print(f"🔄 [手动重发] 已取消 Express 非流式卡顿任务，保持前端不断连并立即换钥重发（第 {manual_retries} 次）。")
                    if manual_retries <= max_manual_retries:
                        continue
                    err_code, err_formatted = 499, "手动重发次数已达上限。"
                except asyncio.CancelledError:
                    tracker.finalize_cancelled(partial_output=False)
                    raise
                except Exception as e_call:
                    err_code, err_formatted = extract_upstream_error(e_call)
                    err_retry_after = extract_retry_after_seconds(e_call, err_formatted)
                    is_auth_or_billing = is_express_auth_or_billing_error(e_call, err_code)
                    is_retryable = is_retryable_exception(e_call)

            # ---------- 2B. 当前轮次使用 Studio Cookie 直连 ----------
            else:
                print(f"🚀 [上游请求] 正在使用 [{target['label']}] 调用模型 {request_obj.model}。")
                cookie_ns_tel: Dict[str, Any] = {}
                try:
                    cookie_ns_resp = await _await_or_abort(
                        cookie_upstream.execute_once(
                            request_obj, cookie_req, telemetry=cookie_ns_tel
                        )
                    )
                    tracker.sync_from_cookie_telemetry(cookie_ns_tel)
                    if getattr(cookie_ns_resp, "status_code", 200) == 499 or cookie_ns_tel.get("cancelled"):
                        tracker.finalize_cancelled(partial_output=False, by_console=tracker.is_live_aborted())
                    else:
                        tracker.finalize_success(
                            target,
                            is_cookie=True,
                            ttft=None,
                            gen_time=float(cookie_ns_tel.get("gen_time") or 0.0),
                            finish_reason=str(cookie_ns_tel.get("finish_reason") or "stop"),
                            raw_finish_reason=str(cookie_ns_tel.get("raw_finish_reason") or ""),
                            has_tool_calls=bool(cookie_ns_tel.get("tool_calls")),
                            has_usage=bool(cookie_ns_tel.get("has_usage")),
                            p_tk=int(cookie_ns_tel.get("p_tk") or 0),
                            cached_tk=int(cookie_ns_tel.get("cached_tk") or 0),
                            th_tk=int(cookie_ns_tel.get("th_tk") or 0),
                            out_tk=int(cookie_ns_tel.get("out_tk") or 0),
                            out_chars=int(cookie_ns_tel.get("out_chars") or 0),
                        )
                    return cookie_ns_resp
                except _ManualRetryError:
                    manual_retries += 1
                    stats.add_retry()
                    tracker.note_manual_retry(target)
                    print(f"🔄 [手动重发] 已取消 Cookie 非流式卡顿任务，保持前端不断连并立即重发（第 {manual_retries} 次）。")
                    if manual_retries <= max_manual_retries:
                        continue
                    err_code, err_formatted = 499, "手动重发次数已达上限。"
                except _ConsoleAbortError:
                    print(f"🛑 [实况中止] 控制台已立即断开 Cookie 非流式请求 {request_obj.model}。")
                    tracker.sync_from_cookie_telemetry(cookie_ns_tel)
                    tracker.finalize_cancelled(partial_output=False, by_console=True)
                    return JSONResponse(
                        status_code=499,
                        content=create_openai_error_response(499, "控制台手动中止，请求已取消。", "client_closed_request"),
                    )
                except asyncio.CancelledError:
                    tracker.sync_from_cookie_telemetry(cookie_ns_tel)
                    tracker.finalize_cancelled(partial_output=False, by_console=tracker.is_live_aborted())
                    raise
                except Exception as e_cookie:
                    tracker.sync_from_cookie_telemetry(cookie_ns_tel)
                    err_code = getattr(e_cookie, "status_code", None) or getattr(e_cookie, "code", None) or 500
                    err_formatted = getattr(e_cookie, "message", None) or str(e_cookie)
                    err_retry_after = extract_retry_after_seconds(e_cookie, err_formatted)
                    is_auth_or_billing = bool(getattr(e_cookie, "is_auth_or_billing", False))
                    is_retryable = bool(getattr(e_cookie, "is_retryable", False))

            # ---------- 2C. 统一处理非流式失败与多凭证退避轮换 ----------
            if is_auth_or_billing:
                dead_targets.add(target["id"])
                tip = _emit_credential_invalid_warning(target, err_code, err_formatted)
                if "【凭证更换提醒】" not in err_formatted:
                    err_formatted = err_formatted + tip

            last_err_code = err_code
            last_err_formatted = err_formatted

            next_target = _peek_next_target()
            can_retry = (
                attempt < max_retries
                and next_target is not None
                and (is_retryable or is_auth_or_billing)
            )
            if can_retry:
                if await _client_gone():
                    tracker.finalize_cancelled(partial_output=False, by_console=tracker.is_live_aborted())
                    return JSONResponse(
                        status_code=499,
                        content=create_openai_error_response(499, "客户端已断开连接，请求已取消。", "client_closed_request"),
                    )
                stats.add_retry()
                wait_target = _compute_smart_retry_wait(
                    backoff_sec,
                    target,
                    next_target,
                    err_retry_after,
                    is_retryable_err=is_retryable,
                )
                tracker.note_attempt_failure(target, err_code, wait_sec=wait_target)
                print(
                    f"⚠️ [自动重试] 非流式模型={request_obj.model} | 凭证 [{target['label']}] 失败 (HTTP {err_code}) | "
                    f"第 {attempt + 1}/{max_retries} 次退避重试，等待 {wait_target}s 后将切换至 [{next_target['label']}] | "
                    f"原因: {err_formatted[:1500]}"
                )
                waited = 0.0
                manual_skip_wait = False
                while waited < wait_target:
                    step = min(0.5, wait_target - waited)
                    sleep_sig = await _sleep_or_abort(step, allow_retry=True)
                    if sleep_sig == "retry":
                        manual_skip_wait = True
                        manual_retries += 1
                        print(f"🔄 [手动重发] 非流式已跳过剩余退避等待，立即换钥重新发起模型 {request_obj.model}。")
                        break
                    aborted_now = (sleep_sig == "abort")
                    waited += step
                    if aborted_now or await _client_gone():
                        is_console_ab = aborted_now or tracker.is_live_aborted()
                        print(f"🛑 [{'实况中止' if is_console_ab else '客户端断开'}] 非流式退避期间收到中止信号，停止重试模型 {request_obj.model}。")
                        tracker.finalize_cancelled(partial_output=False, by_console=is_console_ab)
                        return JSONResponse(
                            status_code=499,
                            content=create_openai_error_response(499, "控制台手动中止，请求已取消。" if is_console_ab else "客户端已断开连接，请求已取消。", "client_closed_request"),
                        )
                if not manual_skip_wait:
                    attempt += 1
                continue

            tracker.note_attempt_failure(target, err_code)
            tracker.finalize_error(err_code, err_formatted)
            _touch_meta(error_code=err_code, error_message=err_formatted[:2000], admin_error_message=err_formatted[:2000])
            # 注意：非流式返回 status_code >= 400 时，main.py 的 stats_tracker_middleware 会统一计 1 次 error
            print(f"❌ [非流式请求失败] 模型={request_obj.model} | 凭证=[{target['label']}] | HTTP {err_code} | {err_formatted[:2000]}")
            return JSONResponse(
                status_code=err_code,
                content=create_openai_error_response(err_code, err_formatted[:2000], "upstream_error"),
            )

        tracker.finalize_error(last_err_code, last_err_formatted)
        _touch_meta(error_code=last_err_code, error_message=last_err_formatted[:2000], admin_error_message=last_err_formatted[:2000])
        return JSONResponse(
            status_code=last_err_code,
            content=create_openai_error_response(last_err_code, last_err_formatted[:2000], "upstream_error"),
        )
    finally:
        if not tracker.finalized:
            tracker.finalize_cancelled(partial_output=False, by_console=tracker.is_live_aborted())
        tracker.finish_live()
