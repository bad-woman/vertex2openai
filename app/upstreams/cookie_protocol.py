"""
batchGraphql 协议组包、Schema 清洗、错误分类与流式响应解析模块。
"""

import re
import json
import time
import uuid
import base64
import hashlib
import asyncio
from typing import Any, Optional, Dict, AsyncGenerator

from models import OpenAIRequest, normalize_content_part
from runtime_state import app_state
import config as app_config
import model_capabilities as mc
from message_processing import (
    _create_safety_ratings_html,
    openai_content_to_wire_parts,
    sanitize_orphan_tool_turns,
    _coerce_tool_response,
    resolve_tool_call_signature,
    signature_from_extra,
    thought_signature_extra,
    _requires_signature,
    _is_image_signature_model,
)
from signature_store import (
    SignatureRecord,
    SignatureState,
    signature_store,
    image_signature_store,
    image_lead_text_signature_store,
    text_signature_store,
    SKIP_VALIDATOR_SENTINEL,
)
from synthetic_wrapper import (
    SyntheticSandboxSpec,
    build_emit_tool_declaration,
    is_builtin_search_tool,
    supports_stream_fc_args,
)
from cookie_auth import (
    STREAM_GENERATE_QUERY_SIGNATURE,
    STREAM_GENERATE_OPERATION_NAME,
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


def _attach_message_signature(parts: list[dict], message: Any, *, prefer_first_text: bool = False) -> None:
    signature, kind = signature_from_extra(message)
    if kind == "image":
        return
    encoded = _encode_wire_signature(signature)
    if not encoded:
        return
    target = None
    if kind == "thought":
        target = next((p for p in reversed(parts) if _is_thought_part(p)), None)
    elif kind == "text":
        seq = parts if prefer_first_text else reversed(parts)
        target = next((p for p in seq
                       if "text" in p and not _is_thought_part(p)), None)
    if target is None and kind != "signature_only":
        target = parts[-1] if parts else None
    if target is None:
        target = {"text": ""}
        parts.append(target)
    target["thoughtSignature"] = encoded


def _ensure_wire_image_model_turn_signatures(parts: list[dict], model_name: str) -> list[dict]:
    """Cookie 通道生图模型历史 model 轮次出站终检（仅强校验生图模型调用，不影响文字模型）。"""
    if not parts:
        return parts

    def _is_plain_text_wire(p: dict) -> bool:
        return (
            not _is_thought_part(p)
            and "functionCall" not in p
            and "functionResponse" not in p
            and "inlineData" not in p
            and "fileData" not in p
            and isinstance(p.get("text"), str)
        )

    has_media = any(
        ("inlineData" in p or "fileData" in p) and not _is_thought_part(p)
        for p in parts
    )
    if has_media:
        cleaned = [
            p for p in parts
            if not (_is_plain_text_wire(p) and not p.get("thoughtSignature") and not p["text"].strip())
        ]
        if cleaned:
            parts = cleaned

    # 合并首图之前相邻的无签名普通文本 Part，确保首图前最多只有一个干净文本 Part
    compact: list[dict] = []
    seen_non_thought_media = False
    for p in parts:
        if _is_thought_part(p):
            compact.append(p)
            continue
        if "inlineData" in p or "fileData" in p:
            seen_non_thought_media = True
            compact.append(p)
            continue
        if (
            not seen_non_thought_media
            and _is_plain_text_wire(p)
            and compact
            and _is_plain_text_wire(compact[-1])
            and not compact[-1].get("thoughtSignature")
            and not p.get("thoughtSignature")
        ):
            compact[-1] = dict(compact[-1], text=compact[-1]["text"] + p["text"])
            continue
        compact.append(p)
    parts = compact

    first_image_bytes: Optional[bytes] = None
    first_non_thought_idx: Optional[int] = None
    for idx, p in enumerate(parts):
        if _is_thought_part(p):
            continue
        if first_non_thought_idx is None:
            first_non_thought_idx = idx
        if "inlineData" in p:
            raw_b = b""
            try:
                raw_b = base64.b64decode(p["inlineData"].get("data", ""))
            except Exception:
                raw_b = b""
            if first_image_bytes is None and raw_b:
                first_image_bytes = raw_b
            if not p.get("thoughtSignature"):
                resolved_sig = image_signature_store.get(raw_b) if raw_b else None
                if not resolved_sig:
                    resolved_sig = SKIP_VALIDATOR_SENTINEL
                p["thoughtSignature"] = _encode_wire_signature(resolved_sig)
        elif "fileData" in p:
            if not p.get("thoughtSignature"):
                p["thoughtSignature"] = _encode_wire_signature(SKIP_VALIDATOR_SENTINEL)

    if first_non_thought_idx is not None:
        first_p = parts[first_non_thought_idx]
        if _is_plain_text_wire(first_p) and not first_p.get("thoughtSignature"):
            resolved_txt_sig = image_lead_text_signature_store.get(
                model_name, first_p["text"], first_image_bytes=first_image_bytes
            )
            if not resolved_txt_sig:
                resolved_txt_sig = SKIP_VALIDATOR_SENTINEL
                print("⚠️ [生图历史] Cookie 通道历史回复中的首段文本思考签名未在缓存命中，已自动补全官方跳过校验哨兵。")
            else:
                print("✅ [生图历史] Cookie 通道已成功从缓存恢复历史生图首段文本的真实思考签名。")
            first_p["thoughtSignature"] = _encode_wire_signature(resolved_txt_sig)

    return parts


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
    is_image_sig_model = _is_image_signature_model(model_name)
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
            parts = openai_content_to_wire_parts(
                content,
                for_model_role=is_model_turn,
                strip_safety_html=(is_model_turn and is_image_sig_model),
            )
            if is_model_turn:
                _attach_message_signature(parts, msg, prefer_first_text=is_image_sig_model)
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
            if is_model_turn and not is_image_sig_model:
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
            if merged[-1]["role"] == "model" and not is_image_sig_model:
                merged[-1]["parts"] = _strip_midturn_wire_text_signatures(merged[-1]["parts"])
            if merged[-1]["parts"] and not (previous_fr and current_fr):
                merged[-1]["parts"].append({"text": "\n\n"})
            merged[-1]["parts"].extend(c["parts"])
        else:
            merged.append(c)

    if is_image_sig_model:
        for _mc in merged:
            if _mc.get("role") == "model":
                _mc["parts"] = _ensure_wire_image_model_turn_signatures(_mc.get("parts") or [], model_name)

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

                inline_data = part.get("inlineData")
                if inline_data:
                    mime_type = inline_data.get("mimeType", "")
                    b64 = inline_data.get("data", "")
                    if mime_type and b64:
                        image_md = f"![Generated Image](data:{mime_type};base64,{b64})"
                        is_th_img = _is_thought_part(part)
                        sig = None if is_th_img else (part.get("thoughtSignature") or cand_sig)
                        try:
                            raw_img_b = base64.b64decode(b64)
                            if sig and not is_th_img:
                                image_signature_store.put(raw_img_b, sig)
                        except Exception:
                            raw_img_b = b""
                        yield ("image", {
                            "markdown": image_md,
                            "raw_bytes": b"" if is_th_img else raw_img_b,
                            "mime_type": mime_type,
                            "b64": b64,
                            "is_thought": is_th_img,
                        })
                    continue

                if part.get("thoughtSignature"):
                    yield ("thought_signature", {
                        "value": part["thoughtSignature"],
                        "part_kind": "thought" if _is_thought_part(part) else ("text" if text else "signature_only"),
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
