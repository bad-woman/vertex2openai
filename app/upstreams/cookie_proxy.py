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
)
from logger import stats
from signature_store import (
    SignatureRecord,
    SignatureState,
    signature_store,
    image_signature_store,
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
)

# ========== 重试与错误分类关键词 ==========
RETRYABLE_KEYWORDS = [
    "resource exhausted",
    "resource_exhausted",
    "try again later",
    "429",
    "500",
    "502",
    "503",
    "504",
    "internal",
    "backend error",
    "quota",
    "rate limit",
    "overloaded",
    "temporarily unavailable",
    "internal error",
    "unavailable",
    "deadline_exceeded",
    "remoteprotocolerror",
    "connecterror",
    "readerror",
    "writeerror",
    "proxyerror",
    "pooltimeout",
    "server disconnected",
    "connection reset",
    "broken pipe",
]

COOKIE_EXPIRED_KEYWORDS = [
    "unauthenticated",
    "login required",
    "session expired",
    "invalid credentials",
    "invalid authentication",
    "autherror",
    "not logged in",
    "cookies",
]

PROJECT_BILLING_KEYWORDS = [
    "requires billing",
    "billing to be enabled",
    "billing account",
    "billing_disabled",
    "has not been used in project",
    "service_disabled",
    "api has not been enabled",
    "is not found and cannot be used",
    "project not found",
    "consumer_invalid",
]

PROJECT_ERROR_HINT = (
    "\n\n💡 【诊断：GCP 项目/计费配置问题】\n"
    "1) 请检查该项目是否已绑定并开启计费（Billing），未开启计费会报 requires billing；\n"
    "2) 请确认控制台填写的 Project ID 是否拼写正确，且已在 Google Cloud 启用了 Vertex AI (Agent Platform) API。"
)

COOKIE_REFRESH_HINT = (
    "\n\n💡 【诊断：Google Cookie 登录态已失效】\n"
    "您的 Google 会话凭证已过期或退出登录。请重新获取 Cookie：\n"
    "电脑端打开 console.cloud.google.com → 按 F12 → Network → 刷新页面 → 复制任意请求的 Cookie 请求头（或用 Cookie-Editor 导出），到大盘「通道与凭证」页粘贴并保存激活。"
)

PREDICT_DENIED_HINT = (
    "\n\n💡 【诊断：Cookie 登录态失效（最常见）或账号无该项目权限】\n"
    "出现 Permission 'aiplatform.endpoints.predict' denied 通常有两种原因：\n"
    "1) 👉 90% 以上情况：Google Cookie 已过期或会话失效（系统将您当成了未登录匿名访问），请重新从浏览器复制最新 Cookie 到大盘保存激活；\n"
    "2) 若您刚刚更换过最新 Cookie 仍报此错：说明当前登录的 Google 账号对所填 Project ID 没有访问权限，请核对 Project ID 或切换对应账号。"
)

_THINKING_RUNAWAY_HINT = (
    "这通常是原生思考在高强度下跑飞或被截断（前端如 SillyTavern 常发 reasoning_effort=xhigh，"
    "会覆盖控制台档位）。解决：控制台“模型参数→思考强度→原生思考控制”选“关闭原生思考”"
    "（可用“保存为该模型专属”只对本模型生效），即忽略前端强度、压到 minimal 并剥离原生思考。"
)
_NO_BODY_HINT = (
    "可能被安全策略拦截或接口行为变化；原始响应样本已写入运行日志，可到大盘“运行日志”页查看。"
)


def _is_project_error(error_msg: str) -> bool:
    """是否为明确的项目计费/API未启用/项目不存在错误。"""
    lower = (error_msg or "").lower()
    return any(kw in lower for kw in PROJECT_BILLING_KEYWORDS)


def _is_predict_permission_denied(error_msg: str) -> bool:
    """是否为 predict 权限拒绝（最常见于 Cookie 失效导致匿名化，其次为项目越权）。"""
    lower = (error_msg or "").lower()
    if _is_project_error(lower):
        return False
    return (
        "aiplatform.endpoints.predict" in lower
        or "permission_denied" in lower
        or ("permission" in lower and "denied" in lower)
        or "not authorized" in lower
    )


def _is_cookie_expired_error(error_msg: str) -> bool:
    """判断是否为 Cookie 过期/会话失效或权限拒绝错误。"""
    lower = (error_msg or "").lower()
    if _is_project_error(lower):
        return False
    return any(kw in lower for kw in COOKIE_EXPIRED_KEYWORDS) or _is_predict_permission_denied(lower)


def _get_auth_or_project_hint(error_msg: str, http_status: int = 200) -> str:
    """根据错误内容精准返回中文排查指引（解决把 Cookie 过期误报为计费问题的 Bug）。"""
    if _is_project_error(error_msg):
        return PROJECT_ERROR_HINT
    if http_status == 401 or any(kw in (error_msg or "").lower() for kw in COOKIE_EXPIRED_KEYWORDS):
        return COOKIE_REFRESH_HINT
    if _is_predict_permission_denied(error_msg) or http_status == 403:
        return PREDICT_DENIED_HINT
    return COOKIE_REFRESH_HINT


def _extract_clean_error_message(raw: Any) -> str:
    """从 batchGraphql 嵌套 JSON 或原始响应文本中提取干净、完整的错误原因（含 details / extensions）。"""
    if isinstance(raw, dict):
        err_dict = raw.get("error") if isinstance(raw.get("error"), dict) else raw
        msg = err_dict.get("message") or raw.get("message")
        code = err_dict.get("code") or (raw.get("extensions") or {}).get("code")
        status = err_dict.get("status") or (raw.get("extensions") or {}).get("status")
        details = err_dict.get("details") or (raw.get("extensions") or {}).get("details") or raw.get("extensions")
        if msg:
            prefix = " / ".join(str(x) for x in (code, status) if x)
            base = f"[{prefix}] {msg}" if prefix else str(msg)
            if details:
                try:
                    det_s = json.dumps(details, ensure_ascii=False)
                except Exception:
                    det_s = str(details)
                if det_s and det_s not in base and det_s != "{}":
                    base += f" | 详情: {det_s[:1200]}"
            return base
        return json.dumps(raw, ensure_ascii=False)[:2000]

    text = str(raw or "").strip()
    if not text:
        return "未知上游错误（响应为空）"

    if text.startswith("{") or text.startswith("["):
        try:
            parsed = json.loads(text)
            items = parsed if isinstance(parsed, list) else [parsed]
            extracted = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                if isinstance(item.get("error"), dict):
                    extracted.append(_extract_clean_error_message(item["error"]))
                for res in (item.get("results") or []):
                    for err in (res.get("errors") or []):
                        if isinstance(err, dict):
                            extracted.append(_extract_clean_error_message(err))
            if extracted:
                return "；".join(extracted)[:2000]
        except Exception:
            pass

    msgs = re.findall(r'"message"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    if msgs:
        cleaned = []
        for raw_m in msgs:
            try:
                cm = json.loads(f'"{raw_m}"')
            except Exception:
                cm = raw_m
            if cm and cm not in cleaned:
                cleaned.append(cm)
        if cleaned:
            return "；".join(cleaned)[:2000]

    if "<html" in text.lower() or "<!doctype" in text.lower():
        title_m = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
        body_clean = re.sub(r"<[^>]+>", " ", text)
        body_clean = re.sub(r"\s+", " ", body_clean).strip()
        if title_m:
            return f"HTML 错误页 ({title_m.group(1).strip()}): {body_clean[:800]}"
        return f"HTML 错误页: {body_clean[:800]}"

    return text[:2000]

def _diagnose_studio_error(err_msg: str, http_status: int = 200) -> str:
    """为 Studio (Cookie) 通道常见错误生成一目了然的中文原因摘要。"""
    low = (err_msg or "").lower()
    if "query_signature_not_found" in low:
        return "Google 已轮换控制台私有接口签名（QUERY_SIGNATURE_NOT_FOUND），需抓包更新 cookie_auth.py 中的 STREAM_GENERATE_QUERY_SIGNATURE"
    if _is_project_error(low):
        return "GCP 项目未开启计费（Billing）或未启用接口"
    if http_status == 401 or any(kw in low for kw in COOKIE_EXPIRED_KEYWORDS):
        return "Google Cookie 已过期或未登录"
    if _is_predict_permission_denied(low) or http_status == 403:
        return "Cookie 登录态失效（最常见）或当前账号对该项目无权限"
    if http_status == 429 or _is_retryable_error(low):
        return "触发上游配额或频率限制（429 Resource Exhausted / 服务繁忙）"
    if "not found" in low or http_status == 404:
        return "请求的模型不存在或在当前项目不可用（404 Not Found）"
    if "invalid argument" in low or http_status == 400:
        return "请求参数不被该模型接受（400 Invalid Argument）"
    return f"上游返回异常（HTTP {http_status}）"


def _safety_html_if_enabled(ratings: Any) -> str:
    """开关打开时把 batchGraphql 的 safetyRatings 渲染成附加块，否则空串。"""
    if not ratings:
        return ""
    if not app_state.get_setting("safety_score", app_config.SAFETY_SCORE):
        return ""
    return _create_safety_ratings_html(ratings)


def _prefill_tpl(user_template: str, is_image_model: bool) -> str:
    """选用续写指令：生图模型在用户未自定义时改用要图片的那句。"""
    tpl = (user_template or "").strip()
    if tpl:
        return tpl
    return DEFAULT_IMAGE_PREFILL_NUDGE if is_image_model else ""


def _prefill_log(mode: str, prefill_text: str) -> str:
    """按模式说明预填充被怎么处理了。"""
    n = len(prefill_text)
    if mode == "keep_turn":
        return (f"🩹 [预填充兼容] 预填充（{n} 字）保留为 model 轮次，其后补一句续写推动语；"
                "输出会把它拼回开头。")
    if mode == "minimal":
        return ("🩹 [预填充兼容] 仅补占位 user 保证不报错；预填充**不会**拼回输出开头"
                "（预设的思考开标签可能因此缺失，酒馆正则会抓不到）。")
    return (f"🩹 [预填充兼容] 预填充（{n} 字）已并入末尾 user 消息作为续写指令，并将拼回输出开头。"
            "若预填充停在半截词/半截标签且模型接不上，可试试「保留模型轮次」。")


def _is_retryable_error(error_msg: str) -> bool:
    """判断错误是否可重试（429 限流 / 500 内部错误 / 502~504 / 网络断连，排除明文安全拦截）"""
    lower = (error_msg or "").lower()
    if any(k in lower for k in ("prohibited_content", "block_reason", "blockreason", "image_safety", "blocklist")):
        return False
    return any(kw in lower for kw in RETRYABLE_KEYWORDS)


class CookieAttemptError(Exception):
    """单次 Cookie 尝试失败异常，供外层跨通道重试器捕获判断。"""
    def __init__(self, status_code: int, message: str, is_retryable: bool = False, is_auth_or_billing: bool = False):
        super().__init__(message)
        self.code = status_code
        self.status_code = status_code
        self.message = message
        self.is_retryable = is_retryable
        self.is_auth_or_billing = is_auth_or_billing


# ========== requestContext 模板 ==========

def _get_experiment_flags() -> str:
    return app_config.EXPERIMENT_FLAGS or ""


def _build_request_context(project_id: str) -> dict:
    return {
        "clientVersion": "boq_cloud-boq-clientweb-vertexaistudio_20261206.10_p0",
        "pagePath": "/agent-platform/studio/multimodal",
        "pageViewId": int(time.time() * 1000) % (10**15),
        "trackingId": str(int(time.time() * 1000000) % (10**17)),
        "backendOverrides": {},
        "clientSessionId": str(uuid.uuid4()).upper(),
        "projectId": project_id,
        "selectedPurview": {"projectId": project_id},
        "jurisdiction": "global",
        "experimentFlagsBinary": _get_experiment_flags(),
        "localizationData": {"locale": "zh_CN", "timezone": "Asia/Hong_Kong"}
    }


# ========== 思考配置 ==========

def _build_thinking_config(model_name: str, request: OpenAIRequest,
                           prefill_active: bool = False) -> Optional[dict]:
    settings = app_state.get_effective_settings(model_name)
    probe_name = getattr(request, "model", None) or model_name
    t = mc.resolve_thinking(probe_name, request, settings, prefill_active=prefill_active)
    if t.get("mode") in ("level", "toggle"):
        cfg: dict = {"includeThoughts": t.get("include_thoughts", True)}
        if t.get("mode") == "level" and t.get("level"):
            cfg["thinkingLevel"] = t["level"].upper()
        return cfg
    return None


# ========== OpenAI → batchGraphql 消息格式转换 ==========

_BUILTIN_SEARCH_NAMES = {
    "google_search", "googlesearch", "google_search_retrieval",
    "web_search", "websearch", "search_web", "browse", "search",
}


def classify_tool_traffic(messages: list, tools: Any = None) -> dict:
    declared = bool(tools)
    builtin_search = False
    custom_names: list = []
    for t in (tools or []):
        if not isinstance(t, dict):
            continue
        if is_builtin_search_tool(t):
            builtin_search = True
            continue
        fn = t.get("function") if isinstance(t.get("function"), dict) else {}
        name = str(fn.get("name") or t.get("name") or "").strip()
        if name:
            custom_names.append(name)

    history = False
    for m in messages or []:
        if getattr(m, "role", None) == "tool" or getattr(m, "tool_calls", None):
            history = True
            break

    return {"declared": declared, "history": history,
            "builtin_search": builtin_search, "custom_names": custom_names}


_SCHEMA_TYPES = {
    "object": "OBJECT", "array": "ARRAY", "string": "STRING",
    "integer": "INTEGER", "number": "NUMBER", "boolean": "BOOLEAN",
}

_COOKIE_SCHEMA_SCALAR_KEYS = {
    "format", "title", "description", "nullable", "pattern",
    "minimum", "maximum", "minLength", "maxLength",
    "minItems", "maxItems", "minProperties", "maxProperties",
}


def _resolve_local_schema_ref(ref: str, root: dict) -> Optional[dict]:
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return None
    curr: Any = root
    for seg in ref[2:].split("/"):
        seg = seg.replace("~1", "/").replace("~0", "~")
        if isinstance(curr, dict) and seg in curr:
            curr = curr[seg]
        else:
            return None
    return curr if isinstance(curr, dict) else None


def _is_null_schema(node: Any) -> bool:
    if not isinstance(node, dict):
        return False
    t = node.get("type")
    return isinstance(t, str) and t.lower() == "null"


def _cookie_ui_schema(schema: Any, _root: Optional[dict] = None, _seen_refs: Optional[set] = None) -> Any:
    """将标准 JSON Schema 安全转换为 batchGraphql 严格 OpenAPI Schema（白名单字段 + $ref 展开 + nullable anyOf 折叠）。"""
    if not isinstance(schema, dict):
        return schema
    root = _root if _root is not None else schema
    seen_refs = _seen_refs if _seen_refs is not None else set()

    if isinstance(schema.get("$ref"), str):
        ref = schema["$ref"]
        if ref not in seen_refs:
            resolved = _resolve_local_schema_ref(ref, root)
            if resolved is not None:
                merged = dict(resolved)
                for k, v in schema.items():
                    if k != "$ref" and k not in merged:
                        merged[k] = v
                return _cookie_ui_schema(merged, root, seen_refs | {ref})

    out: Dict[str, Any] = {}

    # 折叠 Pydantic v2 / OpenAI 常见的可空联合类型 anyOf/oneOf: [T, {"type": "null"}]
    for union_key in ("anyOf", "oneOf"):
        branches = schema.get(union_key)
        if isinstance(branches, list) and branches:
            non_null = [b for b in branches if not _is_null_schema(b)]
            had_null = len(non_null) != len(branches)
            if len(non_null) == 1 and isinstance(non_null[0], dict):
                folded = dict(non_null[0])
                for k, v in schema.items():
                    if k != union_key and k not in folded:
                        folded[k] = v
                res = _cookie_ui_schema(folded, root, seen_refs)
                if isinstance(res, dict) and had_null:
                    res["nullable"] = True
                return res

    raw_type = schema.get("type")
    if isinstance(raw_type, list):
        non_null_t = [t for t in raw_type if str(t).lower() != "null"]
        raw_type = non_null_t[0] if non_null_t else "string"
        if len(non_null_t) != len(schema.get("type") or []):
            out["nullable"] = True
    if not raw_type:
        if isinstance(schema.get("properties"), dict):
            raw_type = "object"
        elif "items" in schema:
            raw_type = "array"
        elif "const" in schema:
            cv = schema["const"]
            if isinstance(cv, bool):
                raw_type = "boolean"
            elif isinstance(cv, int):
                raw_type = "integer"
            elif isinstance(cv, float):
                raw_type = "number"
            else:
                raw_type = "string"
        elif isinstance(schema.get("enum"), list) and schema["enum"]:
            raw_type = "string"
    if raw_type:
        mapped_t = _SCHEMA_TYPES.get(str(raw_type).lower())
        if mapped_t:
            out["type"] = mapped_t

    if "const" in schema and "enum" not in schema and out.get("type") == "STRING":
        out["enum"] = [str(schema["const"])]

    prop_names: set[str] = set()
    for key, value in schema.items():
        if key == "properties" and isinstance(value, dict):
            prop_names = set(value.keys())
            out["properties"] = [
                {"key": name, "value": _cookie_ui_schema(child, root, seen_refs)}
                for name, child in value.items()
            ]
        elif key == "items" and isinstance(value, dict):
            out["items"] = _cookie_ui_schema(value, root, seen_refs)
        elif key in ("anyOf", "oneOf") and isinstance(value, list):
            non_null_b = [b for b in value if not _is_null_schema(b)]
            if len(non_null_b) != len(value):
                out["nullable"] = True
            if non_null_b:
                out["anyOf"] = [_cookie_ui_schema(item, root, seen_refs) for item in non_null_b]
        elif key == "enum" and isinstance(value, list):
            # Vertex OpenAPI Schema 仅允许在 STRING 类型上使用 enum
            if out.get("type") == "STRING":
                out["enum"] = [str(v) for v in value]
        elif key == "required" and isinstance(value, list):
            out["required"] = [str(r) for r in value if isinstance(r, str)]
        elif key in _COOKIE_SCHEMA_SCALAR_KEYS:
            out[key] = value

    if "required" in out:
        if prop_names:
            filtered_req = [r for r in out["required"] if r in prop_names]
            if filtered_req:
                out["required"] = filtered_req
            else:
                out.pop("required", None)
        else:
            out.pop("required", None)

    return out


def _tool_function(tool: Any) -> dict:
    return tool.get("function") if isinstance(tool, dict) and isinstance(tool.get("function"), dict) else {}


def _normalized_tool_name(tool: Any) -> str:
    fn = _tool_function(tool)
    return str(fn.get("name") or (tool.get("name") if isinstance(tool, dict) else "") or "").strip()


def _is_builtin_search_name(name: str) -> bool:
    return name.lower().replace("-", "_") in _BUILTIN_SEARCH_NAMES


def _build_function_declarations(tools: Any) -> tuple[list[dict], bool]:
    declarations = []
    builtin_search = False
    for tool in tools or []:
        if not isinstance(tool, dict):
            continue
        if is_builtin_search_tool(tool):
            builtin_search = True
            continue
        name = _normalized_tool_name(tool)
        if not name:
            continue
        fn = _tool_function(tool)
        declaration = {"name": name}
        if fn.get("description") is not None:
            declaration["description"] = fn["description"]
        raw_params = fn.get("parameters")
        if isinstance(raw_params, dict):
            converted = _cookie_ui_schema(raw_params)
            # Vertex OpenAPI Schema 对无参 OBJECT 建议省略 parameters，避免空 properties 触发 400
            if isinstance(converted, dict) and (converted.get("properties") or converted.get("type") != "OBJECT"):
                declaration["parameters"] = converted
        declarations.append(declaration)
    return declarations, builtin_search


def _build_tool_config(tool_choice: Any, function_names: list[str]) -> Optional[dict]:
    if tool_choice is None:
        mode, allowed = "AUTO", None
    elif isinstance(tool_choice, str):
        choice = tool_choice.lower()
        if choice == "none":
            mode, allowed = "NONE", None
        elif choice == "required":
            mode, allowed = "ANY", function_names or None
        else:
            mode, allowed = "AUTO", None
    elif isinstance(tool_choice, dict):
        name = _normalized_tool_name(tool_choice)
        t_type = str(tool_choice.get("type") or "").strip().lower()
        if name and name in function_names:
            mode, allowed = "ANY", [name]
        elif name and _is_builtin_search_name(name):
            mode, allowed = "ANY", None
        elif name:
            mode, allowed = "AUTO", None
        elif t_type == "none":
            mode, allowed = "NONE", None
        elif t_type in ("required", "any"):
            mode, allowed = "ANY", (function_names or None)
        else:
            mode, allowed = "AUTO", None
    else:
        mode, allowed = "AUTO", None

    config = {"mode": mode}
    if allowed:
        config["allowedFunctionNames"] = allowed
    return {"functionCallingConfig": config}


def _stream_fc_args_error(error_msg: str) -> bool:
    lower = (error_msg or "").lower()
    stream_terms = (
        "streamfunctioncallarguments",
        "stream_function_call_arguments",
        "streaming function call",
        "partialargs",
        "partial_args",
    )
    reject_terms = (
        "unsupported", "not supported", "unknown field", "unknown name", "unrecognized",
        "invalid argument", "invalid value", "cannot use", "not enabled", "only supported",
    )
    return any(term in lower for term in stream_terms) and any(term in lower for term in reject_terms)


def _native_tool_error(error_msg: str) -> bool:
    lower = (error_msg or "").lower()
    tool_terms = ("functiondeclaration", "function declaration", "functioncallingconfig",
                  "function calling", "toolconfig", "tool config", "variables.tools")
    reject_terms = ("unsupported", "not supported", "unknown field", "unrecognized",
                    "invalid argument", "invalid value", "cannot use", "not enabled")
    return any(term in lower for term in tool_terms) and any(term in lower for term in reject_terms)


def _native_tool_error_response(status_code: int, payload: str) -> bool:
    if status_code != 200:
        return _native_tool_error(payload)
    has_error_envelope = bool(re.search(r'"errors?"\s*:', payload or ""))
    return has_error_envelope and _native_tool_error(payload)


def _stable_cookie_tool_call_id(response_id: str, call_index: int, name: str, args: Any) -> str:
    canonical = json.dumps(args or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(f"{response_id}\0{call_index}\0{name}\0{canonical}".encode()).hexdigest()[:20]
    return f"call_{digest}"


def _signature_bytes_from_wire(value: Any) -> Optional[bytes]:
    if isinstance(value, bytes):
        return value or None
    if not isinstance(value, str) or not value:
        return None
    try:
        return base64.b64decode(value, validate=True) or None
    except Exception:
        return value.encode("utf-8")


def _openai_tool_call(response_id: str, call_index: int, call: dict) -> dict:
    name, args = call["name"], call.get("args") or {}
    call_id = call.get("id") or _stable_cookie_tool_call_id(response_id, call_index, name, args)
    signature = _signature_bytes_from_wire(call.get("thought_signature"))
    if signature:
        signature_store.put_record(call_id, SignatureRecord(SignatureState.SIGNED, signature))
    elif call_index > 0:
        signature_store.put_unsigned_follower(call_id)
    else:
        signature_store.put_no_thought(call_id)
    payload = {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
    }
    extra = thought_signature_extra(signature)
    if extra:
        payload["extra_content"] = extra
    return payload


def _plain_text_of(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    out = []
    for p in (content or []):
        p = normalize_content_part(p)
        if isinstance(p, dict) and p.get("type") == "text":
            out.append(p.get("text", ""))
    if out:
        return "\n".join(out)
    try:
        return json.dumps(content, ensure_ascii=False)
    except Exception:
        return str(content)


def _encode_wire_signature(signature: Optional[bytes]) -> Optional[str]:
    return base64.b64encode(signature).decode("ascii") if signature else None


def _parse_function_args(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _ordinary_wire_parts_from_extra(message: Any) -> Optional[list[dict]]:
    google = ((getattr(message, "extra_content", None) or {}).get("google") or {})
    raw = google.get("ordinary_parts")
    if not isinstance(raw, list):
        return None
    parts = []
    for item in raw:
        if not isinstance(item, dict) or item.get("kind") not in {"text", "thought", "signature_only"}:
            return None
        text = item.get("text")
        if not isinstance(text, str) or (item["kind"] == "text" and "data:image/" in text):
            return None
        part = {"text": text}
        if item["kind"] == "thought":
            part["thought"] = True
        if item.get("thought_signature"):
            part["thoughtSignature"] = item["thought_signature"]
        parts.append(part)
    return parts


def _attach_message_signature(parts: list[dict], message: Any) -> None:
    signature, kind = signature_from_extra(message)
    encoded = _encode_wire_signature(signature)
    if not encoded:
        return
    target = None
    if kind == "thought":
        target = next((p for p in reversed(parts) if _is_thought_part(p)), None)
    elif kind == "text":
        target = next((p for p in reversed(parts)
                       if "text" in p and not _is_thought_part(p)), None)
    if target is None and kind != "signature_only":
        target = parts[-1] if parts else None
    if target is None:
        target = {"text": ""}
        parts.append(target)
    target["thoughtSignature"] = encoded


def _is_standalone_wire_model_turn(messages: list, idx: int) -> bool:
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


def _strip_midturn_wire_text_signatures(parts: list) -> list:
    """在合并两条相邻 model 消息前，清理前一段普通文本 Part 上的 thoughtSignature（保留图片/工具必需签名），
    避免合并后签名落在轮次中间位置或留下无签名的孤立 thought Part。"""
    cleaned = []
    stripped_any = False
    for p in parts:
        is_protected = (
            "functionCall" in p
            or "functionResponse" in p
            or "inlineData" in p
            or "fileData" in p
        )
        if not is_protected and "thoughtSignature" in p:
            stripped_any = True
            if not _is_thought_part(p) and (p.get("text") in (None, "")):
                continue
            p = {k: v for k, v in p.items() if k != "thoughtSignature"}
        cleaned.append(p)
    if stripped_any and not any(p.get("thoughtSignature") for p in cleaned):
        cleaned = [p for p in cleaned if not _is_thought_part(p)]
    return cleaned


def _convert_messages_to_contents(
    messages: list,
    model_name: str = "",
    native_tools: bool = True,
    *,
    allow_text_sig_cache: bool = True,
) -> tuple:
    contents = []
    system_parts = []
    if native_tools:
        messages = sanitize_orphan_tool_turns(messages or [])
    require_sig = _requires_signature(model_name)
    tool_sig_fallback_cnt = [0]
    call_names = {}
    for message in messages or []:
        for tc in (getattr(message, "tool_calls", None) or []):
            tc_id = str((tc or {}).get("id") or "")
            fn_name = str(((tc or {}).get("function") or {}).get("name") or "")
            if tc_id and fn_name:
                call_names[tc_id] = fn_name

    for msg_idx, msg in enumerate(messages):
        role = msg.role
        content = msg.content
        if role in ("system", "developer"):
            if isinstance(content, str):
                system_parts.append(content)
            else:
                for p in (content or []):
                    p = normalize_content_part(p)
                    if isinstance(p, dict) and p.get("type") == "text":
                        system_parts.append(p.get("text", ""))
            continue

        if role == "tool":
            name = getattr(msg, "name", None) or call_names.get(getattr(msg, "tool_call_id", "") or "")
            if native_tools and name:
                contents.append({"role": "user", "parts": [{
                    "functionResponse": {"name": name, "response": _coerce_tool_response(content)}
                }]})
            else:
                body = _plain_text_of(content)
                contents.append({"role": "user",
                                 "parts": [{"text": f"[工具执行结果 · {name or 'tool'}]\n{body}"}]})
            continue

        tool_calls = getattr(msg, "tool_calls", None)
        if role in ("assistant", "model") and tool_calls:
            if not native_tools:
                lines = []
                for tc in tool_calls:
                    fn = (tc or {}).get("function") or {}
                    lines.append(f"[请求调用工具 · {fn.get('name', 'unknown')}] 参数：{fn.get('arguments', '{}')}")
                said = _plain_text_of(content)
                if said:
                    lines.insert(0, said)
                contents.append({"role": "model", "parts": [{"text": "\n".join(lines)}]})
                continue

            call_parts = []
            for tool_index, tc in enumerate(tool_calls):
                fn = (tc or {}).get("function") or {}
                explicit_sig, _ = signature_from_extra(tc)
                _, signature = resolve_tool_call_signature(
                    str((tc or {}).get("id") or ""),
                    require_signature=(require_sig and tool_index == 0),
                    explicit_signature=explicit_sig,
                    explicit_unsigned=tool_index > 0,
                    fallback_counter=tool_sig_fallback_cnt,
                )
                part = {"functionCall": {
                    "name": str(fn.get("name") or "unknown"),
                    "args": _parse_function_args(fn.get("arguments", {})),
                }}
                encoded = _encode_wire_signature(signature)
                if encoded:
                    part["thoughtSignature"] = encoded
                call_parts.append(part)

            ordinary_parts = _ordinary_wire_parts_from_extra(msg)
            if ordinary_parts is not None:
                msg_sig_chk, _ = signature_from_extra(msg)
                has_any_sig = any(p.get("thoughtSignature") for p in ordinary_parts) or bool(msg_sig_chk)
                if not has_any_sig:
                    ordinary_parts = [p for p in ordinary_parts if not _is_thought_part(p)]
            if ordinary_parts is None:
                ordinary_parts = []
                msg_sig_chk, _ = signature_from_extra(msg)
                reasoning = getattr(msg, "reasoning_content", None)
                if reasoning and msg_sig_chk:
                    ordinary_parts.append({"text": reasoning, "thought": True})
                ordinary_parts.extend(openai_content_to_wire_parts(content, for_model_role=True))
                _attach_message_signature(ordinary_parts, msg)

            google = ((getattr(msg, "extra_content", None) or {}).get("google") or {})
            order = google.get("part_order")
            if isinstance(order, list):
                parts, used_calls, used_ordinary = [], set(), set()
                for item in order:
                    if not isinstance(item, dict):
                        continue
                    idx = item.get("index")
                    if item.get("type") == "tool_call" and isinstance(idx, int) and 0 <= idx < len(call_parts):
                        parts.append(call_parts[idx])
                        used_calls.add(idx)
                    elif item.get("type") == "ordinary" and isinstance(idx, int) and 0 <= idx < len(ordinary_parts):
                        parts.append(ordinary_parts[idx])
                        used_ordinary.add(idx)
                parts.extend(p for i, p in enumerate(ordinary_parts) if i not in used_ordinary)
                parts.extend(p for i, p in enumerate(call_parts) if i not in used_calls)
            else:
                # 严格遵守 Gemini 生成因果拓扑：先输出思考/正文 (ordinary_parts)，最后发起函数调用 (call_parts)！
                parts = ordinary_parts + call_parts

            has_signed_fc = any("functionCall" in p_chk and p_chk.get("thoughtSignature") for p_chk in parts)
            if has_signed_fc:
                for p_ord in parts:
                    if "functionCall" not in p_ord and not _is_thought_part(p_ord) and "inlineData" not in p_ord:
                        p_ord.pop("thoughtSignature", None)
            for p in parts:
                if "inlineData" in p and "thoughtSignature" not in p:
                    b64_str = p["inlineData"].get("data", "")
                    try:
                        raw_b = base64.b64decode(b64_str)
                        resolved_sig = image_signature_store.get(raw_b)
                    except Exception:
                        resolved_sig = None
                    if not resolved_sig and require_sig:
                        p["thoughtSignature"] = _encode_wire_signature(SKIP_VALIDATOR_SENTINEL)
                    elif resolved_sig:
                        p["thoughtSignature"] = _encode_wire_signature(resolved_sig)
            contents.append({"role": "model", "parts": parts})
            continue

        gemini_role = "model" if role in ("assistant", "model") else "user"
        is_model_turn = (gemini_role == "model")
        parts = (_ordinary_wire_parts_from_extra(msg)
                 if is_model_turn else None)
        if parts is not None:
            msg_sig_chk, _ = signature_from_extra(msg)
            has_any_sig = any(p.get("thoughtSignature") for p in parts) or bool(msg_sig_chk)
            if not has_any_sig:
                parts = [p for p in parts if not _is_thought_part(p)]
        if parts is None:
            parts = openai_content_to_wire_parts(content, for_model_role=is_model_turn)
            if is_model_turn:
                _attach_message_signature(parts, msg)
                if (
                    allow_text_sig_cache
                    and require_sig
                    and not getattr(msg, "_is_prefill_stub", False)
                    and _is_standalone_wire_model_turn(messages, msg_idx)
                    and parts
                    and not any(p.get("thoughtSignature") for p in parts)
                    and all("inlineData" not in p and "fileData" not in p for p in parts)
                ):
                    c_sig, c_kind = text_signature_store.get(model_name, _plain_text_of(content))
                    encoded_c = _encode_wire_signature(c_sig)
                    if encoded_c:
                        if c_kind == "signature_only":
                            parts.append({"text": "", "thoughtSignature": encoded_c})
                        else:
                            t_part = next(
                                (p for p in reversed(parts) if "text" in p and not _is_thought_part(p)),
                                None,
                            )
                            if t_part is not None:
                                t_part["thoughtSignature"] = encoded_c
                            else:
                                parts.append({"text": "", "thoughtSignature": encoded_c})
        if parts:
            if is_model_turn:
                for p in parts:
                    if "inlineData" in p and "thoughtSignature" not in p:
                        b64_str = p["inlineData"].get("data", "")
                        try:
                            raw_b = base64.b64decode(b64_str)
                            resolved_sig = image_signature_store.get(raw_b)
                        except Exception:
                            resolved_sig = None
                        if not resolved_sig and require_sig:
                            p["thoughtSignature"] = _encode_wire_signature(SKIP_VALIDATOR_SENTINEL)
                        elif resolved_sig:
                            p["thoughtSignature"] = _encode_wire_signature(resolved_sig)
            contents.append({"role": gemini_role, "parts": parts})

    merged: list = []
    for c in contents:
        if merged and merged[-1]["role"] == c["role"]:
            previous_fr = bool(merged[-1]["parts"]) and all(
                "functionResponse" in p for p in merged[-1]["parts"])
            current_fr = bool(c["parts"]) and all("functionResponse" in p for p in c["parts"])
            previous_has_fc = any("functionCall" in p for p in (merged[-1]["parts"] or []))
            if previous_fr != current_fr or previous_has_fc:
                merged.append(c)
                continue
            if merged[-1]["role"] == "model":
                merged[-1]["parts"] = _strip_midturn_wire_text_signatures(merged[-1]["parts"])
            if merged[-1]["parts"] and not (previous_fr and current_fr):
                merged[-1]["parts"].append({"text": "\n\n"})
            merged[-1]["parts"].extend(c["parts"])
        else:
            merged.append(c)

    if tool_sig_fallback_cnt[0] > 0:
        print(f"ℹ️ [工具历史] 已为历史记录中 {tool_sig_fallback_cnt[0]} 处旧工具调用自动补全官方免校验哨兵（请求不受影响）。")

    system_text = "\n".join(t for t in system_parts if t) if system_parts else None
    return merged, system_text


async def build_batch_graphql_body_async(
    project_id: str,
    model_name: str,
    request: OpenAIRequest,
    prefill_active: bool = False,
    force_search: bool = False,
    native_tools: bool = True,
    sandbox_spec: Optional[SyntheticSandboxSpec] = None,
    enable_stream_fc_args: bool = False,
) -> dict:
    return await asyncio.to_thread(
        _build_batch_graphql_body,
        project_id,
        model_name,
        request,
        prefill_active,
        force_search,
        native_tools,
        sandbox_spec,
        enable_stream_fc_args,
    )


def _build_batch_graphql_body(
    project_id: str,
    model_name: str,
    request: OpenAIRequest,
    prefill_active: bool = False,
    force_search: bool = False,
    native_tools: bool = True,
    sandbox_spec: Optional[SyntheticSandboxSpec] = None,
    enable_stream_fc_args: bool = False,
) -> dict:
    contents, system_text = _convert_messages_to_contents(
        request.messages,
        model_name=model_name,
        native_tools=native_tools,
        allow_text_sig_cache=(not bool(sandbox_spec and sandbox_spec.enabled)),
    )
    model_path = f"projects/{project_id}/locations/global/publishers/google/models/{model_name}"

    settings = app_state.get_effective_settings(model_name)
    profile = mc.apply_sampling_policy(mc.get_profile(model_name), settings)
    allowed = profile["allowed_sampling"]

    gen_config = {}

    if profile["is_image"]:
        gen_config["responseModalities"] = ["TEXT", "IMAGE"]
        img_cfg = {}
        size = mc.resolve_image_size(model_name, request, settings)
        if size:
            img_cfg["imageSize"] = size
        ar = mc.resolve_aspect_ratio(model_name, request, settings)
        if ar:
            img_cfg["aspectRatio"] = ar
        if img_cfg:
            gen_config["imageConfig"] = img_cfg
        thinking_config = _build_thinking_config(model_name, request, prefill_active=prefill_active)
        if thinking_config:
            gen_config["thinkingConfig"] = thinking_config
        if "nano-banana" in (model_name or "").lower():
            gen_config["mediaResolution"] = "MEDIA_RESOLUTION_HIGH"
    else:
        if "temperature" in allowed and request.temperature is not None:
            gen_config["temperature"] = request.temperature
        if "top_p" in allowed and request.top_p is not None:
            gen_config["topP"] = request.top_p
        if "max_output_tokens" in allowed:
            mv = request.max_tokens if request.max_tokens is not None else getattr(request, "max_completion_tokens", None)
            if mv is not None:
                _fake_on_c = bool(app_state.get_setting("fake_streaming", app_config.FAKE_STREAMING_ENABLED))
                _is_real_stream_c = bool(getattr(request, "stream", False) and not _fake_on_c)
                _clamped_mv = mc.clamp_max_output_tokens(model_name or "", mv, is_real_stream=_is_real_stream_c)
                if _clamped_mv is not None:
                    gen_config["maxOutputTokens"] = _clamped_mv

        thinking_config = _build_thinking_config(model_name, request, prefill_active=prefill_active)
        if thinking_config:
            gen_config["thinkingConfig"] = thinking_config

        if getattr(request, "response_format", None) is not None:
            fmt = request.response_format
            fmt_type = fmt.get("type", "") if isinstance(fmt, dict) else getattr(fmt, "type", "")
            if fmt_type == "json_object":
                gen_config["responseMimeType"] = "application/json"
            elif fmt_type == "json_schema":
                gen_config["responseMimeType"] = "application/json"
                json_schema_obj = fmt.get("json_schema") if isinstance(fmt, dict) else getattr(fmt, "json_schema", None)
                schema = (
                    json_schema_obj.get("schema")
                    if isinstance(json_schema_obj, dict)
                    else getattr(json_schema_obj, "schema", None)
                )
                if isinstance(schema, dict) and schema:
                    converted_schema = _cookie_ui_schema(schema)
                    if isinstance(converted_schema, dict) and converted_schema:
                        gen_config["responseSchema"] = converted_schema

    _want_scores = bool(app_state.get_setting("safety_score", app_config.SAFETY_SCORE))
    _threshold = "BLOCK_NONE" if _want_scores else "OFF"
    safety_settings = [
        {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": _threshold},
        {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": _threshold},
        {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": _threshold},
        {"category": "HARM_CATEGORY_HARASSMENT", "threshold": _threshold},
        {"category": "HARM_CATEGORY_JAILBREAK", "threshold": _threshold},
    ]
    if profile["is_image"] and "nano-banana" in (model_name or "").lower():
        safety_settings.extend([
            {"category": "HARM_CATEGORY_IMAGE_HATE", "threshold": "OFF"},
            {"category": "HARM_CATEGORY_IMAGE_DANGEROUS_CONTENT", "threshold": "OFF"},
            {"category": "HARM_CATEGORY_IMAGE_HARASSMENT", "threshold": "OFF"},
            {"category": "HARM_CATEGORY_IMAGE_SEXUALLY_EXPLICIT", "threshold": "OFF"},
        ])

    variables = {
        "contents": contents,
        "model": model_path,
        "generationConfig": gen_config,
        "safetySettings": safety_settings,
    }

    if system_text:
        variables["systemInstruction"] = {"parts": [{"text": system_text}]}

    if request.stop and "stop_sequences" in allowed:
        gen_config["stopSequences"] = request.stop if isinstance(request.stop, list) else [request.stop]

    declarations, declared_search = _build_function_declarations(request.tools) if native_tools else ([], False)
    if profile["is_image"]:
        declarations = []

    choice_name = _normalized_tool_name(request.tool_choice) if isinstance(request.tool_choice, dict) else ""
    declared_custom_names = {item["name"] for item in declarations}
    forced_search = bool(
        choice_name
        and choice_name not in declared_custom_names
        and _is_builtin_search_name(choice_name)
    )
    tools_disabled = isinstance(request.tool_choice, str) and request.tool_choice.lower() == "none"
    _wants_search = (force_search or declared_search or forced_search
                     or (hasattr(request, 'model') and mc.has_search_suffix(request.model or "")))

    selected_declarations = []
    use_google_search = False
    if not tools_disabled:
        if forced_search:
            use_google_search = bool(profile["supports_search"])
        elif declarations:
            selected_declarations = declarations
        elif _wants_search and profile["supports_search"]:
            use_google_search = True

    active_sandbox = bool(native_tools and sandbox_spec and sandbox_spec.enabled and not profile["is_image"])
    if active_sandbox:
        base_decls = [] if sandbox_spec.strip_client_tools else list(declarations)
        s_decl = build_emit_tool_declaration(
            sandbox_spec.emit_tool_name,
            for_cookie=True,
        )
        base_decls.append({
            "name": s_decl["name"],
            "description": s_decl["description"],
            "parameters": _cookie_ui_schema(s_decl["parameters"]),
        })
        fc_cfg: Dict[str, Any] = {"mode": "ANY"}
        if not sandbox_spec.real_tool_names:
            fc_cfg["allowedFunctionNames"] = [sandbox_spec.emit_tool_name]
        if enable_stream_fc_args and supports_stream_fc_args(model_name, check_sdk=False):
            fc_cfg["streamFunctionCallArguments"] = True
        variables["tools"] = [{"functionDeclarations": base_decls}]
        variables["toolConfig"] = {
            "functionCallingConfig": fc_cfg,
        }
    elif selected_declarations:
        variables["tools"] = [{"functionDeclarations": selected_declarations}]
        function_names = [item["name"] for item in selected_declarations]
        variables["toolConfig"] = _build_tool_config(request.tool_choice, function_names)
    elif tools_disabled and declarations:
        # 即使 tool_choice=none，历史若含工具轮次仍需保留声明并配合 mode=NONE 禁用本轮调用
        variables["tools"] = [{"functionDeclarations": declarations}]
        function_names = [item["name"] for item in declarations]
        variables["toolConfig"] = _build_tool_config(request.tool_choice, function_names)
    elif use_google_search:
        variables["tools"] = [{"googleSearch": {}}]

    return {
        "requestContext": _build_request_context(project_id),
        "querySignature": STREAM_GENERATE_QUERY_SIGNATURE,
        "operationName": STREAM_GENERATE_OPERATION_NAME,
        "variables": variables,
    }


# ========== batchGraphql 流式响应解析 ==========

async def _iter_json_objects(response) -> AsyncGenerator[dict, None]:
    buffer = ""
    async for chunk in response.aiter_text():
        if not chunk:
            continue
        buffer += chunk

        while True:
            start = buffer.find('{')
            if start == -1:
                buffer = ""
                break

            brace_count = 0
            in_string = False
            escape = False
            end = -1

            for i in range(start, len(buffer)):
                c = buffer[i]
                if escape:
                    escape = False
                    continue
                if c == '\\':
                    escape = True
                    continue
                if c == '"':
                    in_string = not in_string
                    continue
                if not in_string:
                    if c == '{':
                        brace_count += 1
                    elif c == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            end = i
                            break

            if end == -1:
                buffer = buffer[start:]
                break

            json_str = buffer[start:end + 1]
            buffer = buffer[end + 1:]

            try:
                yield json.loads(json_str)
            except json.JSONDecodeError:
                pass


_FINISH_FILTERED = {"SAFETY", "PROHIBITED_CONTENT", "RECITATION", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "MODEL_ARMOR"}


def _map_finish_reason(raw: str | None) -> str:
    r = (raw or "").upper()
    if r in ("MAX_TOKENS", "CONTINUATION", "MALFORMED_FUNCTION_CALL", "MALFORMED_RESPONSE", "UNEXPECTED_TOOL_CALL"):
        return "length"
    if r in _FINISH_FILTERED:
        return "content_filter"
    return "stop"


def _is_thought_part(part: dict) -> bool:
    t = part.get("thought")
    if isinstance(t, str):
        return t.strip().lower() == "true"
    return bool(t)


_DEBUG_OPAQUE_KEYS = frozenset({
    "data",
    "thoughtSignature",
    "thought_signature",
    "continuation_token",
    "continuationToken",
})


def _compact_debug_obj(val: Any, _depth: int = 0) -> Any:
    """递归精简调试对象：折叠 Base64/签名并首尾节选长正文，完整保留尾部 finishReason / usageMetadata / safetyRatings。"""
    if _depth > 8:
        return "<嵌套过深已省略>"
    if isinstance(val, dict):
        out = {}
        for k, v in val.items():
            if k == "sdk_http_response" and isinstance(v, dict):
                headers = v.get("headers")
                req_id = ""
                if isinstance(headers, dict):
                    for hk, hv in headers.items():
                        if str(hk).lower() == "x-goog-request-id":
                            req_id = str(hv)
                            break
                if req_id:
                    out["request_id"] = req_id
                continue
            if k in _DEBUG_OPAQUE_KEYS and isinstance(v, str) and len(v) > 40:
                out[k] = f"<已省略 {len(v)} 字符>"
                continue
            out[k] = _compact_debug_obj(v, _depth + 1)
        return out
    if isinstance(val, list):
        if len(val) > 12:
            head_items = [_compact_debug_obj(x, _depth + 1) for x in val[:6]]
            tail_items = [_compact_debug_obj(x, _depth + 1) for x in val[-3:]]
            return head_items + [f"<已省略 {len(val) - 9} 项>"] + tail_items
        return [_compact_debug_obj(x, _depth + 1) for x in val]
    if isinstance(val, str) and len(val) > 220:
        omitted = len(val) - 180
        return f"{val[:90]} …[已省略 {omitted} 字]… {val[-90:]}"
    return val


def _summ_obj(obj: dict, width: int = 4000) -> str:
    compacted = _compact_debug_obj(obj)
    try:
        s = json.dumps(compacted, ensure_ascii=False)
    except Exception:
        s = str(compacted)
    s = re.sub(
        r'"(data|thoughtSignature|thought_signature|continuation_token|continuationToken)":\s*"[A-Za-z0-9+/=_-]{40,}"',
        r'"\1": "<长Base64已省略>"',
        s,
    )
    if len(s) <= width:
        return s
    head = max(400, int(width * 0.55))
    tail = max(400, width - head - 24)
    return f"{s[:head]} …[总长超限，已省略中间 {len(s) - head - tail} 字]… {s[-tail:]}"


class _RawSampler:
    def __init__(self, keep: int = 2):
        self.keep = keep
        self.head: list = []
        self.tail: list = []
        self.count = 0

    def add(self, obj: dict):
        self.count += 1
        if len(self.head) < self.keep:
            self.head.append(_summ_obj(obj))
        else:
            self.tail.append(_summ_obj(obj))
            if len(self.tail) > self.keep:
                self.tail.pop(0)

    def dump(self) -> str:
        if self.count == 0:
            return "（上游未返回任何可解析的 JSON 对象）"
        lines = [f"共 {self.count} 个对象；首尾样本："]
        lines += [f"  ▸ {s}" for s in self.head]
        if self.tail:
            lines.append("  …")
            lines += [f"  ▸ {s}" for s in self.tail]
        return "\n".join(lines)


def _extract_from_results(obj: dict):
    if "error" in obj:
        yield ("error", obj["error"])
        return
    if isinstance(obj.get("errors"), list) and obj["errors"]:
        for top_err in obj["errors"]:
            yield ("error", top_err)
        if not obj.get("results"):
            return

    results = obj.get("results", [])
    for result in results:
        if "errors" in result:
            for err in result["errors"]:
                yield ("error", err)
            continue

        data = result.get("data")
        if not data:
            continue

        pf = data.get("promptFeedback")
        if isinstance(pf, dict):
            br = str(pf.get("blockReason") or "")
            if br and not br.upper().endswith("UNSPECIFIED"):
                msg = br
                if pf.get("blockReasonMessage"):
                    msg += f"（{pf['blockReasonMessage']}）"
                yield ("blocked", msg)

        candidates = data.get("candidates", [])
        for candidate in candidates:
            content_obj = candidate.get("content") or {}
            parts = content_obj.get("parts") or []
            cand_sig = candidate.get("thoughtSignature") or next(
                (p.get("thoughtSignature") for p in parts if isinstance(p, dict) and p.get("thoughtSignature")),
                None,
            )

            for part in parts:
                text = part.get("text", "")
                if text:
                    if _is_thought_part(part):
                        yield ("thought", text)
                    else:
                        yield ("text", text)

                function_call = part.get("functionCall")
                if isinstance(function_call, dict):
                    fc_name = str(function_call.get("name") or "").strip()
                    fc_args = function_call.get("args") if isinstance(function_call.get("args"), dict) else {}
                    fc_partial = function_call.get("partialArgs") if isinstance(function_call.get("partialArgs"), list) else []
                    fc_wc = bool(function_call.get("willContinue"))
                    has_oneof_disc = "data" in part
                    fc_explicit_end = (
                        function_call.get("willContinue") is False
                        and not text
                        and not _is_thought_part(part)
                        and not part.get("inlineData")
                        and (part.get("data") == "functionCall" if has_oneof_disc else True)
                    )
                    if fc_name or fc_args or fc_partial or fc_wc or fc_explicit_end:
                        yield ("function_call", {
                            "id": str(function_call.get("id") or "").strip() or None,
                            "name": fc_name,
                            "args": fc_args,
                            "partialArgs": fc_partial,
                            "willContinue": fc_wc,
                            "thought_signature": part.get("thoughtSignature") or None,
                        })
                        continue

                if part.get("thoughtSignature"):
                    yield ("thought_signature", {
                        "value": part["thoughtSignature"],
                        "part_kind": "thought" if _is_thought_part(part) else ("text" if text else "signature_only"),
                    })

                inline_data = part.get("inlineData")
                if inline_data:
                    mime_type = inline_data.get("mimeType", "")
                    b64 = inline_data.get("data", "")
                    if mime_type and b64:
                        image_md = f"![Generated Image](data:{mime_type};base64,{b64})"
                        sig = part.get("thoughtSignature") or cand_sig
                        try:
                            raw_img_b = base64.b64decode(b64)
                            if sig:
                                image_signature_store.put(raw_img_b, sig)
                        except Exception:
                            raw_img_b = b""
                        yield ("image", {
                            "markdown": image_md,
                            "raw_bytes": raw_img_b,
                            "mime_type": mime_type,
                            "b64": b64,
                        })

            finish_reason = candidate.get("finishReason")
            if finish_reason and not str(finish_reason).upper().endswith("UNSPECIFIED"):
                ratings = candidate.get("safetyRatings")
                if ratings:
                    yield ("safety", ratings)
                yield ("finish", str(finish_reason))

        usage = data.get("usageMetadata")
        if isinstance(usage, dict) and usage:
            yield ("usage", usage)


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


# ========== OpenAI SSE 格式化 ==========

def _append_merged_ordinary_meta(
    ordinary_list: list,
    order_list: list,
    metadata: dict,
) -> int:
    """合并相邻同类型（text / thought）普通增量块，消除流式上千碎字典膨胀，并仅在收尾时发出唯一一次。"""
    kind = metadata.get("kind")
    if (
        ordinary_list
        and order_list
        and order_list[-1].get("type") == "ordinary"
        and order_list[-1].get("index") == len(ordinary_list) - 1
        and kind in ("text", "thought")
        and ordinary_list[-1].get("kind") == kind
        and not ordinary_list[-1].get("thought_signature")
    ):
        prev = ordinary_list[-1]
        add_txt = metadata.get("text") or ""
        if add_txt:
            prev["text"] = (prev.get("text") or "") + add_txt
        if metadata.get("thought_signature") and not prev.get("thought_signature"):
            prev["thought_signature"] = metadata["thought_signature"]
        return len(ordinary_list) - 1

    idx = len(ordinary_list)
    ordinary_list.append(dict(metadata))
    order_list.append({"type": "ordinary", "index": idx})
    return idx


def _make_openai_chunk(
    response_id: str,
    model: str,
    content: str = None,
    reasoning_content: str = None,
    finish_reason: str = None,
    role: str = None,
    tool_calls: Optional[list[dict]] = None,
    extra_content: Optional[dict] = None,
) -> str:
    delta = {}
    if role:
        delta["role"] = role
    if content is not None:
        delta["content"] = content
    if reasoning_content is not None:
        delta["reasoning_content"] = reasoning_content
    if tool_calls is not None:
        delta["tool_calls"] = tool_calls
    if extra_content is not None:
        delta["extra_content"] = extra_content

    chunk = {
        "id": response_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "delta": delta,
            "finish_reason": finish_reason,
        }]
    }
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


def _sse_heartbeat() -> str:
    return ": keep-alive\n\n"


def _make_usage_chunk(response_id: str, model: str, usage: dict) -> str:
    chunk = {
        "id": response_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [],
        "usage": usage,
    }
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


# ========== 认证解析 ==========

def _get_cookie_string() -> str:
    return app_config.GOOGLE_COOKIE or app_state.get_google_cookie() or ""


def _get_project_id() -> str:
    return app_config.GOOGLE_PROJECT_ID or app_state.get_project_id() or ""


def _wants_usage(request_obj: OpenAIRequest) -> bool:
    opts = getattr(request_obj, "stream_options", None)
    if isinstance(opts, dict):
        return bool(opts.get("include_usage"))
    return False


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
                    async for obj in _iter_json_objects(_F(response.text)):
                        sampler.add(obj)
                        for et, data in _extract_from_results(obj):
                            if et == "text":
                                if fc_assembler.synthetic_hit:
                                    continue
                                full_text += data
                                raw_text_only += data
                            elif et == "thought":
                                reasoning_text += data
                            elif et == "image":
                                img_md = data["markdown"] if isinstance(data, dict) else str(data)
                                img_b = data.get("raw_bytes", b"") if isinstance(data, dict) else b""
                                if img_b:
                                    pending_img_bytes.append(img_b)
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
                    async for obj in _iter_json_objects(_FakeResponse(response.text)):
                        sampler.add(obj)
                        for event_type, data in _extract_from_results(obj):
                            if event_type == "text":
                                if fc_assembler.synthetic_hit:
                                    continue
                                full_text += data
                                raw_text_only_ns += data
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
                                if img_b:
                                    pending_nonstream_imgs.append(img_b)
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