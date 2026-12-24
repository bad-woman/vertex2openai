from collections import OrderedDict
from functools import partial
import re
from typing import Any, Optional, Tuple

import google.genai
from fastapi import Request
from fastapi.responses import JSONResponse
from google import genai

from models import OpenAIRequest
from upstreams.base import BaseUpstream
from api_helpers import (
    create_generation_config,
    create_openai_error_response,
    execute_unified_completion,
)
from message_processing import (
    create_gemini_prompt,
    apply_prefill_compat,
    apply_console_injection,
    select_prefill_template as _prefill_tpl,
    format_prefill_compat_log as _prefill_log,
)
from http_options import get_http_options, should_use_priority_paygo
import model_capabilities as mc
from runtime_state import app_state
import config as app_config
from schema_validation import SchemaValidationError, validate_request_schemas
from synthetic_wrapper import (
    SyntheticSandboxSpec,
    create_sandbox_spec,
    inject_express_gen_config,
    supports_stream_fc_args,
)


_THINK_SUFFIX_RE = re.compile(r"-think-(?:minimal|low|medium|high|xhigh|off|none)$")
_EXPRESS_LOCATION_RE = re.compile(r"^[a-z0-9-]+$")
_EXPRESS_MULTI_REGIONS = frozenset({"us", "eu"})
DEFAULT_VERTEX_BASE_URL = "https://aiplatform.googleapis.com/"


def _normalize_model_name(model_name: str) -> tuple[str, bool]:
    raw_name = (model_name or "").strip()
    is_grounded_search = False
    while True:
        low = raw_name.lower()
        if low.endswith("-search"):
            is_grounded_search = True
            raw_name = raw_name[:-len("-search")]
            continue
        m_th = _THINK_SUFFIX_RE.search(low)
        if m_th:
            raw_name = raw_name[:m_th.start()]
            continue
        break
    return raw_name, is_grounded_search


def _build_thinking_config(base_model_name: str, request: OpenAIRequest, is_image_model: bool,
                           prefill_active: bool = False) -> dict | None:
    settings = app_state.get_effective_settings(base_model_name)
    # 传入 request（含原始 request.model 后缀）以便识别 -think-xxx 内联后缀
    probe_name = getattr(request, "model", None) or base_model_name
    t = mc.resolve_thinking(probe_name, request, settings, prefill_active=prefill_active)
    if t.get("mode") is None:
        return None

    thinking_config = {"include_thoughts": t.get("include_thoughts", True)}

    if t["mode"] == "level" and t.get("level"):
        genai_version_str = getattr(google.genai, "__version__", "1.0.0")
        try:
            parts = genai_version_str.split(".")
            sdk_supports_level = (int(parts[0]) >= 2) or (int(parts[0]) == 1 and int(parts[1]) >= 51)
        except Exception:
            sdk_supports_level = False

        if sdk_supports_level:
            thinking_config["thinking_level"] = str(t["level"]).upper()
        else:
            print(f"⚠️ [推理配置] 当前 google-genai 版本 {genai_version_str} 不支持 thinking_level，已自动跳过该参数。")

    if app_state.get_setting("debug_outbound", False):
        print(f"🔎 [出站调试] Express 通道 模型={base_model_name} thinkingConfig={thinking_config}")

    return thinking_config


_ENDPOINT_LOGGED = False
_CLIENT_CACHE: "OrderedDict[tuple, Any]" = OrderedDict()
_CLIENT_CACHE_MAX = 64


def _client_cache_key(api_key: str, http_options: Any = None) -> tuple:
    base_url = getattr(http_options, "base_url", None) or app_config.VERTEX_BASE_URL or ""
    timeout = getattr(http_options, "timeout", None) or 0
    headers = tuple(sorted((str(k), str(v)) for k, v in (getattr(http_options, "headers", None) or {}).items()))
    return (
        api_key,
        str(base_url),
        int(timeout) if isinstance(timeout, (int, float)) else 0,
        str(app_config.PROXY_URL or ""),
        str(app_config.SSL_CERT_FILE or ""),
        headers,
    )


def create_express_genai_client(
    api_key: str,
    http_options: Any = None,
    *,
    use_cache: bool = True,
) -> Any:
    """按 Google 官方 Gemini Enterprise Agent Platform (Express Mode) 规范初始化或复用 genai.Client。
    优先使用官方最新参数 enterprise=True，若运行环境为较旧版 google-genai SDK 则自动回退至等价的 vertexai=True。
    默认按 Key 与网络配置缓存复用底层 HTTP 连接池，避免每次请求或 429 重试重复建立连接与 TLS 握手。
    """
    cache_key = _client_cache_key(api_key, http_options) if use_cache else None
    if cache_key is not None and cache_key in _CLIENT_CACHE:
        _CLIENT_CACHE.move_to_end(cache_key)
        return _CLIENT_CACHE[cache_key]

    kwargs: dict[str, Any] = {"api_key": api_key}
    if http_options is not None:
        kwargs["http_options"] = http_options
    try:
        client = genai.Client(enterprise=True, **kwargs)
    except TypeError:
        client = genai.Client(vertexai=True, **kwargs)

    if cache_key is not None:
        _CLIENT_CACHE[cache_key] = client
        while len(_CLIENT_CACHE) > _CLIENT_CACHE_MAX:
            _CLIENT_CACHE.popitem(last=False)
    return client


def _log_resolved_endpoint(client: Any) -> None:
    global _ENDPOINT_LOGGED
    if _ENDPOINT_LOGGED:
        return
    _ENDPOINT_LOGGED = True
    try:
        is_vertex = getattr(client, "vertexai", None)
        api = client._api_client
        base_url = getattr(api._http_options, "base_url", None)
        api_version = getattr(api._http_options, "api_version", None)
        scope = "全局端点（URL 无 location 段）" if base_url == "https://aiplatform.googleapis.com/" \
            else "自定义/区域端点"
        mode_tag = "Enterprise/Vertex AI" if is_vertex else "Developer API"
        print(f"🌐 [上游端点] 标准模式解析结果（{mode_tag}）：base_url={base_url} api_version={api_version} "
              f"project={api.project} location={api.location} → {scope}。")
    except Exception as e:
        print(f"⚠️ [上游端点] 读取端点解析结果失败（不影响调用）：{e}")


def resolve_express_base_url(location: str) -> Optional[str]:
    """根据目标部署区域解析 Vertex AI 真实端点域名（Base URL）。
    - 若环境变量设置了自定义反代 VERTEX_BASE_URL，返回 None（保留用户反代地址，不覆盖）；
    - 空字符串或 global 返回 None（走 SDK 默认 https://aiplatform.googleapis.com/）；
    - 多区域 us / eu 返回官方 REP 域名 https://aiplatform.{loc}.rep.googleapis.com/；
    - 合法单区域（^[a-z0-9-]+$）返回 https://{loc}-aiplatform.googleapis.com/。
    """
    if (app_config.VERTEX_BASE_URL or "").strip():
        return None
    loc = str(location or "").strip().lower()
    if not loc or loc == "global":
        return None
    if loc in _EXPRESS_MULTI_REGIONS:
        return f"https://aiplatform.{loc}.rep.googleapis.com/"
    if _EXPRESS_LOCATION_RE.fullmatch(loc) and not loc.startswith("-") and not loc.endswith("-"):
        return f"https://{loc}-aiplatform.googleapis.com/"
    return None


def resolve_express_model_path(base_model_name: str, settings: dict,
                               key_project_id: str = "",
                               *,
                               location_override: Optional[str] = None) -> str:
    if base_model_name.startswith(("projects/", "publishers/", "models/")):
        return base_model_name

    if location_override is not None:
        location = str(location_override or "").strip().lower()
    else:
        location = str(settings.get("express_location", "") or "").strip().lower()
    if not location:
        return base_model_name
    if not (_EXPRESS_LOCATION_RE.fullmatch(location) and not location.startswith("-") and not location.endswith("-")):
        return base_model_name

    # 严格只使用当前 Key 自身绑定的 Project ID，不借用 Cookie 通道的全局 Project ID（防跨号 403）
    project = str(key_project_id or "").strip()
    if not project:
        return base_model_name

    return f"projects/{project}/locations/{location}/publishers/google/models/{base_model_name}"


class ExpressSDKUpstream(BaseUpstream):
    """官方 API Key Express Mode 渠道处理器（支持多 Key 轮询与跨通道 Cookie 互备）。"""

    def prepare_express_context(
        self,
        orig_request_obj: OpenAIRequest,
        *,
        disable_sandbox: bool = False,
    ) -> Tuple[Optional[dict], Optional[JSONResponse]]:
        """在独立副本上预处理消息、预填充与生成参数（不污染原请求对象，供多 Key 复用；支持 disable_sandbox 无沙箱降级构建）。"""
        try:
            validate_request_schemas(orig_request_obj)
        except SchemaValidationError as exc:
            return None, JSONResponse(
                status_code=400,
                content=create_openai_error_response(400, str(exc), "invalid_request_error"),
            )

        base_model_name, is_grounded_search = _normalize_model_name(orig_request_obj.model)
        request_obj = orig_request_obj.model_copy(deep=True)
        _inj_settings = app_state.get_effective_settings(base_model_name)
        profile = mc.get_profile(base_model_name)
        is_image_model = profile["is_image"]

        prefill_text = ""
        prefill_active = False
        _injected, _inj_notes = apply_console_injection(
            request_obj.messages,
            system_text=_inj_settings.get("inject_system_instruction", ""),
            prefill_text=_inj_settings.get("inject_prefill", ""),
            has_tools=bool(getattr(request_obj, "tools", None)),
            is_image_model=is_image_model,
            allow_image_prefill=bool(_inj_settings.get("inject_prefill_for_image", False)),
        )
        if not disable_sandbox:
            for _n in _inj_notes:
                print(_n)
        if _injected is not request_obj.messages:
            request_obj = request_obj.model_copy(update={"messages": _injected})

        if disable_sandbox:
            sandbox_spec = SyntheticSandboxSpec(enabled=False, bypass_reason="工具解码异常自动剥壳降级")
        else:
            sandbox_spec = create_sandbox_spec(base_model_name, request_obj, _inj_settings)
        synth_tool_name = sandbox_spec.emit_tool_name if sandbox_spec.enabled else ""

        _prefill_mode = _inj_settings.get("prefill_mode", app_config.DEFAULT_SETTINGS["prefill_mode"])
        if _prefill_mode != "off" or synth_tool_name:
            new_msgs, prefill_text, prefill_active = apply_prefill_compat(
                request_obj.messages,
                _prefill_mode,
                allow_model_last=not profile["requires_user_last_turn"],
                instruction_template=_prefill_tpl(_inj_settings.get("prefill_instruction", ""), is_image_model),
                cot_guard=not is_image_model,
                synthetic_tool_name=synth_tool_name,
                has_callable_client_tools=bool(sandbox_spec.real_tool_names),
            )
            if new_msgs is not request_obj.messages:
                request_obj = request_obj.model_copy(update={"messages": new_msgs})
                if prefill_active:
                    print(_prefill_log(_prefill_mode, prefill_text))
            if prefill_active and _inj_settings.get("prefill_suppress_thinking", True):
                print("🧠 [预填充兼容] 已按模型压制原生思考（可在控制台关闭），让预设思维链接管。")

        gen_config_dict = create_generation_config(request_obj)
        thinking_config = _build_thinking_config(
            base_model_name, request_obj, is_image_model,
            prefill_active=prefill_active,
        )
        if thinking_config:
            gen_config_dict["thinking_config"] = thinking_config

        _tools_disabled = isinstance(request_obj.tool_choice, str) and request_obj.tool_choice.lower() == "none"
        _has_custom_fc = any(
            isinstance(t, dict) and t.get("function_declarations")
            for t in (gen_config_dict.get("tools") or [])
        )
        if is_grounded_search and not _tools_disabled:
            if _has_custom_fc:
                print(
                    f"ℹ️ [搜索增强] 模型 {base_model_name} 请求携带自定义函数工具，"
                    "Vertex AI 不支持与 google_search 同请求混用，已优先保留自定义函数工具。"
                )
            else:
                search_tool = {"google_search": {}}
                if "tools" in gen_config_dict and isinstance(gen_config_dict["tools"], list):
                    if search_tool not in gen_config_dict["tools"]:
                        gen_config_dict["tools"].append(search_tool)
                else:
                    gen_config_dict["tools"] = [search_tool]
                print(f"🔎 [搜索增强] 已为模型 {base_model_name} 启用 Google Search 工具。")

        sandbox_spec.prefill_text = prefill_text or ""
        sandbox_spec.has_prefill = bool(prefill_active)
        if sandbox_spec.enabled:
            _fake_on = bool(app_state.get_setting("fake_streaming", app_config.FAKE_STREAMING_ENABLED))
            _real_stream = bool(request_obj.stream and not _fake_on and not is_image_model)
            _use_stream_fc = bool(_real_stream and supports_stream_fc_args(base_model_name))
            inject_express_gen_config(gen_config_dict, sandbox_spec, enable_stream_fc_args=_use_stream_fc)
            _mode_label = "真流式" if _real_stream else ("假流式·原生一元" if request_obj.stream else "非流式·原生一元")
            print(
                f"🛡️ [抗截断] Express 通道已启用工具传输 | 工具={sandbox_spec.emit_tool_name} | 模式={_mode_label}"
                + (" | 流式参数分片=已启用" if _use_stream_fc else "")
            )

        prompt_func = partial(
            create_gemini_prompt,
            model_name=base_model_name,
            allow_text_sig_cache=(not bool(synth_tool_name)),
        )

        from api_helpers import print_outbound_debug_report
        print_outbound_debug_report(
            channel="Express",
            model_name=base_model_name,
            gen_config_dict=gen_config_dict,
            messages=request_obj.messages,
            prefill_text=prefill_text,
        )

        _resolved_tk_info = mc.resolve_thinking(
            getattr(orig_request_obj, "model", None) or base_model_name,
            orig_request_obj,
            _inj_settings,
            prefill_active=prefill_active,
        )
        _has_search_tool = bool(
            any(isinstance(t, dict) and "google_search" in t for t in (gen_config_dict.get("tools") or []))
        )

        return {
            "request_obj": request_obj,
            "base_model_name": base_model_name,
            "inj_settings": _inj_settings,
            "gen_config_dict": gen_config_dict,
            "prompt_func": prompt_func,
            "prefill_text": prefill_text,
            "prefill_active": bool(prefill_active),
            "has_search": _has_search_tool,
            "thinking_resolved": _resolved_tk_info,
            "is_image_model": is_image_model,
            "sandbox_spec": sandbox_spec,
            "synthetic_tool_name": sandbox_spec.emit_tool_name if sandbox_spec.enabled else "",
        }, None

    def build_key_call_spec(
        self,
        ctx: dict,
        key_record: dict,
        *,
        location_override: Optional[str] = None,
    ) -> dict:
        """为当前选中的 Express Key 构建专属 Client 与绑定了其 Project ID 的模型路径。"""
        express_api_key = key_record["key"]
        base_model_name = ctx["base_model_name"]
        effective_location = (
            str(location_override or "").strip().lower()
            if location_override is not None
            else str(ctx["inj_settings"].get("express_location", "") or "").strip().lower()
        )
        model_to_call = resolve_express_model_path(
            base_model_name,
            ctx["inj_settings"],
            key_project_id=key_record.get("project_id", ""),
            location_override=location_override,
        )
        is_pinned_path = (model_to_call != base_model_name)
        resolved_base_url = resolve_express_base_url(effective_location) if is_pinned_path else None
        priority_paygo = should_use_priority_paygo(model_to_call)
        client_to_use = create_express_genai_client(
            api_key=express_api_key,
            http_options=get_http_options(base_url=resolved_base_url, priority_paygo=priority_paygo),
        )
        _log_resolved_endpoint(client_to_use)
        actual_endpoint = (
            getattr(getattr(getattr(client_to_use, "_api_client", None), "_http_options", None), "base_url", None)
            or resolved_base_url
            or (app_config.VERTEX_BASE_URL or "").strip()
            or DEFAULT_VERTEX_BASE_URL
        )
        if is_pinned_path:
            print(
                f"🌐 [上游端点] Key #{key_record.get('index', 0) + 1} 已钉定 location：{model_to_call}"
                f" | endpoint={actual_endpoint}"
            )

        return {
            "client": client_to_use,
            "model_to_call": model_to_call,
            "effective_location": effective_location,
            "base_url": resolved_base_url,
            "endpoint": actual_endpoint,
            "fallback_model": (base_model_name if is_pinned_path else None),
            "fallback_client_factory": (
                lambda: create_express_genai_client(
                    api_key=express_api_key,
                    http_options=get_http_options(base_url=None, priority_paygo=False),
                )
            ),
        }

    async def chat_completions(self, request_obj: OpenAIRequest, fastapi_request: Request):
        return await execute_unified_completion(
            request_obj=request_obj,
            fastapi_request=fastapi_request,
            primary_channel="express",
            express_upstream=self,
        )
