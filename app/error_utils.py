"""
上游错误诊断、HTTP 状态码映射、重试退避提取与坏凭证识别模块。

从原 api_helpers.py 精准拆离，api_helpers.py 保留同名兼容导出以确保所有既有调用方零破坏。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx

import config as app_config
from runtime_state import app_state


def get_retry_settings() -> tuple[int, float]:
    """读取重试配置。总请求次数 = retry_max + 1。"""
    try:
        retry_max = int(app_state.get_setting("retry_max", app_config.DEFAULT_SETTINGS["retry_max"]))
    except (TypeError, ValueError):
        retry_max = app_config.DEFAULT_SETTINGS["retry_max"]
    try:
        backoff = float(
            app_state.get_setting(
                "retry_backoff_seconds", app_config.DEFAULT_SETTINGS["retry_backoff_seconds"]
            )
        )
    except (TypeError, ValueError):
        backoff = app_config.DEFAULT_SETTINGS["retry_backoff_seconds"]
    return max(0, min(50, retry_max)), max(0.0, min(120.0, backoff))


def _mask_key_short(key: str) -> str:
    k = str(key or "").strip()
    if len(k) <= 10:
        return "****"
    return f"{k[:6]}…{k[-4:]}"


def redact_sensitive_text(text: str, *, hide_projects: bool = True) -> str:
    """全面脱敏敏感凭据、代理地址、私有端点与（可选）GCP 项目标识。"""
    s = str(text or "")
    if not s:
        return ""

    # 1. URL 查询参数里的密钥
    s = re.sub(r"([?&](?:key|api_key|apikey|token|access_token)=)[^&\s'\"<>]+", r"\1***", s, flags=re.IGNORECASE)
    # 2. 常见云密钥 / Bearer / SAPISIDHASH / Google Cookie 值
    s = re.sub(r"\bAQ\.[A-Za-z0-9._-]{10,}\b", "***", s)
    s = re.sub(r"\bAIza[A-Za-z0-9_-]{20,}\b", "***", s)
    s = re.sub(r"\bya29\.[A-Za-z0-9._-]{12,}\b", "***", s)
    s = re.sub(r"\bsk-[A-Za-z0-9_-]{16,}\b", "***", s)
    s = re.sub(
        r"\b(?:Bearer|SAPISIDHASH|SAPISID1PHASH|SAPISID3PHASH)\s+[A-Za-z0-9._:/+=-]+",
        "[auth-redacted]",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"\b(?:__Secure-[13]P(?:APISID|SID|SIDCC|PSID)|SAPISID|HSID|SSID|APISID|SID)=[^;\s'\"<>]+",
        "[cookie-redacted]",
        s,
    )
    # 3. 带账密的代理 URL 与已配置的 PROXY_URL 主机地址
    s = re.sub(r"(?:https?|socks[45]h?)://[^\s'\"<>@]+@[^\s'\"<>]+", "[proxy-redacted]", s, flags=re.IGNORECASE)
    raw_proxy = str(app_config.PROXY_URL or "").strip()
    if raw_proxy:
        s = s.replace(raw_proxy, "[proxy-redacted]")
        try:
            parsed_p = urlparse(raw_proxy)
            if parsed_p.netloc:
                s = s.replace(parsed_p.netloc, "[proxy-redacted]")
            if parsed_p.hostname and parsed_p.hostname not in ("localhost", "127.0.0.1"):
                s = s.replace(parsed_p.hostname, "[proxy-redacted]")
        except Exception:
            pass
    # 4. 私有控制台上游地址与账单/控制台链接
    s = re.sub(r"cloudconsole-pa\.clients6\.google\.com[^\s'\"<>]*", "[upstream-endpoint]", s, flags=re.IGNORECASE)
    s = re.sub(r"https?://console\.(?:cloud|developers)\.google\.com[^\s'\"<>]*", "[console-url]", s, flags=re.IGNORECASE)

    if hide_projects:
        s = re.sub(r"projects/[^/\s'\"`<>\\]+", "projects/***", s, flags=re.IGNORECASE)
        s = re.sub(r"([?&]project=)[^&\s'\"<>]+", r"\1***", s, flags=re.IGNORECASE)
        s = re.sub(
            r"\bproject(?:\s+id|\s+number)?\s*[:=#]\s*['\"`]?[A-Za-z0-9][A-Za-z0-9_-]{3,}['\"`]?",
            "project ***",
            s,
            flags=re.IGNORECASE,
        )
        s = re.sub(r"第\s*#\d+\s*个\s*Express API Key（[^）]*）", "上游凭证", s)
        s = re.sub(r"Express Key\s*#\d+(?:\s*\([^)]*\))?", "上游凭证", s)

    return s


def sanitize_public_error_message(status_code: int, message: str) -> str:
    """将面向外部 OpenAI 客户端的错误文案做内外分流与严格脱敏，杜绝泄露内部凭证/项目/代理/通道实现。"""
    code = int(status_code or 500)
    raw = str(message or "").strip()
    low = raw.lower()

    if code == 499 or "请求已取消" in raw or "客户端已断开" in raw or "控制台手动中止" in raw:
        return "请求已取消。"

    if any(
        k in low
        for k in (
            "提示词阶段拦截", "block_reason", "静默过滤", "prohibited_content",
            "finish_reason=safety", "image_safety", "recitation", "blocklist",
        )
    ):
        return "请求或回复被上游安全策略拦截，请调整提示词内容后重试。"

    if any(
        k in low
        for k in (
            "只返回了思考过程", "只返回了思考", "返回了空内容", "返回了空对象",
            "未返回任何有效内容", "未返回图片或正文", "未返回任何内容",
            "解码格式异常", "malformed_response", "malformed_function_call", "unexpected_tool_call",
        )
    ):
        return "模型本次未输出有效正文（可能思考耗尽额度、返回空结果或格式异常），请重试或调整请求参数。"

    # 代理/本地网络传输中断（避免透出 PROXY_URL / 内网 IP / 异常堆栈）
    if any(
        k in low
        for k in (
            "remoteprotocolerror", "connecterror", "readerror", "writeerror",
            "proxyerror", "pooltimeout", "server disconnected", "connection reset",
            "broken pipe", "all connection attempts failed", "tunnel connection failed",
            "certificate verify failed", "studio 代理异常", "studio 代理请求异常",
            "代理连接中断", "连接中断",
        )
    ):
        return "上游网络连接中断，请稍后重试。"

    # 服务端未配置凭证或凭证/计费/Cookie/私有签名等内部运维问题
    if any(
        k in low
        for k in (
            "未配置任何可用", "未配置 google", "未配置 cookie", "指定的 express api key 为空",
        )
    ):
        return "服务暂未就绪（上游凭证未配置），请联系管理员处理。"

    if code in (401, 403) or any(
        k in low
        for k in (
            "api_key_invalid", "api key not valid", "unauthenticated",
            "permission_denied", "aiplatform.endpoints.predict",
            "requires billing", "billing to be enabled", "billing account", "billing_disabled",
            "account_suspended", "consumer_invalid",
            "cookie", "sapisid", "query_signature_not_found",
            "凭证更换提醒", "通道与凭证", "cookie_auth.py",
            "google_cookie", "google_project_id",
            "has not been used in project", "service_disabled", "api has not been enabled",
            "project not found", "gcp 项目", "studio 权限错误", "studio 鉴权",
        )
    ):
        if code == 401 or any(k in low for k in ("api_key_invalid", "api key not valid", "unauthenticated", "cookie", "sapisid")):
            return "上游服务鉴权异常（HTTP 401），请联系管理员处理。"
        return "上游服务权限或计费配置异常（HTTP 403），请联系管理员处理。"

    # 频率限制 / 配额耗尽
    if code == 429 or any(k in low for k in ("resource_exhausted", "too many requests", "rate limit", "quota")):
        return "上游服务当前繁忙或触发频率限制（HTTP 429），请稍后重试。"

    # 404（保留无敏感信息的续传缓冲过期提示；其余统一不暴露项目与区域路径）
    if code == 404 or ("not found" in low and ("publisher model" in low or "locations/" in low or "projects/" in low)):
        if "未找到响应缓冲" in raw:
            return "未找到对应的响应缓冲（可能已过期）。"
        return "请求的模型不可用或不存在（HTTP 404），请检查模型名称。"

    # 5xx 瞬时异常 / 超时
    if code in (500, 502, 503, 504) or any(
        k in low for k in ("unavailable", "overloaded", "deadline_exceeded", "上游响应超时", "服务内部错误", "服务繁忙")
    ):
        return f"上游服务暂时繁忙或响应异常（HTTP {code}），请稍后重试。"

    # 400 客户端请求参数问题：保留对调用方有帮助的安全提示，剥离内部详情与控制台指引
    if code == 400 or "invalid_argument" in low:
        if "organization policy" in low or "allowedmodels" in low:
            return "当前模型未开放访问权限（HTTP 400），请更换其他模型。"
        if "model turn" in low or "预填充" in raw:
            return "当前模型不支持以 assistant 消息结尾（HTTP 400），请调整消息顺序。"
        if "thinking" in low or "思考档位" in raw:
            return "当前模型不支持所请求的思考参数或思考档位冲突（HTTP 400）。"
        if any(
            k in low
            for k in (
                "tools[", "response_format", "must be a json object",
                "maximum depth", "maximum node count", "serialized-size limit",
                "circular reference", "unsupported json schema type", "must be an object",
                "must be an array", "must be strings", "is not a valid json schema",
            )
        ):
            return redact_sensitive_text(raw, hide_projects=True)[:400]
        return "请求参数不被上游模型接受（HTTP 400），请检查请求格式与参数。"

    # 兜底：彻底剥离上游 details、运维提示、控制台引导、HTML 页与敏感字段
    cleaned = re.split(r"(?:\s*\|\s*(?:details=|详情[:：])|\n\n[👉💡]|【凭证更换提醒】)", raw, maxsplit=1)[0]
    cleaned = re.sub(r"【[^】]*】\s*", "", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = redact_sensitive_text(cleaned, hide_projects=True)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if (
        not cleaned
        or len(cleaned) > 260
        or any(tok in cleaned.lower() for tok in ("traceback", "控制台", "大盘", "studio", "express", "batchgraphql", "{", "}"))
    ):
        return f"上游请求处理失败（HTTP {code}），请稍后重试。"
    return cleaned


def create_openai_error_response(
    status_code: int,
    message: str,
    error_type: str,
    *,
    sanitize_public: bool = True,
) -> Dict[str, Any]:
    safe_message = (
        sanitize_public_error_message(status_code, str(message or ""))
        if sanitize_public
        else redact_sensitive_text(str(message or ""), hide_projects=False)
    )
    return {
        "error": {
            "message": safe_message,
            "type": error_type,
            "code": status_code,
            "param": None,
        }
    }


def _diagnose_express_error(code: int, msg: str, status_str: str = "") -> str:
    """为 Express SDK 通道的常见报错生成清晰的中文诊断说明。"""
    low = f"{status_str} {msg}".lower()
    if any(
        k in low
        for k in (
            "提示词阶段拦截", "block_reason", "静默过滤", "prohibited_content",
            "finish_reason=safety", "image_safety", "recitation", "blocklist",
        )
    ):
        return "请求或回复被 Google 安全策略拦截（不可重试），请检查提示词内容"
    if any(
        k in low
        for k in (
            "只返回了思考过程", "返回了空内容", "返回了空对象", "未返回任何有效内容",
            "解码格式异常", "malformed_response", "malformed_function_call",
        )
    ):
        return "模型未输出有效正文（思考耗尽额度、返回空候选或解码格式异常，不可重试）"
    if any(
        k in low
        for k in (
            "remoteprotocolerror", "connecterror", "readerror", "writeerror",
            "proxyerror", "pooltimeout", "server disconnected", "connection reset",
        )
    ):
        return "本地到 Google 上游的网络或代理连接中断"
    if "requires billing" in low or "billing to be enabled" in low:
        return "该项目未开启计费（Billing），请确认此 Key 关联的 Project ID 已启用计费，或更换/删除该 Key"
    if "api_key_invalid" in low or "api key not valid" in low or code == 401:
        return "Express API Key 无效或已失效（401），请在「通道与凭证」页检查或更换 Key"
    if code == 403 or "permission_denied" in low or ("permission" in low and "denied" in low):
        return "权限被拒绝（403）：该 API Key 无权访问目标项目/模型，或该 Key 所属项目受限"
    if code == 404 or "not found" in low:
        if "publisher model" in low or "locations/" in low:
            return "目标模型在当前区域（location）或项目中不存在（404），建议将「标准模式 location」设为 global 或默认"
        return "请求的模型名称不存在或尚未在 Express 通道开放（404）"
    if code == 429 or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return "触发上游配额或并发频率限制（429 Resource Exhausted）"
    if code == 400 or "invalid_argument" in low:
        if "model turn" in low:
            return "当前模型不支持以 assistant 预填充结尾（400），请在控制台开启「预填充兼容模式」"
        if "thinking" in low:
            return "当前模型不支持所请求的思考档位或思考参数冲突（400）"
        return "请求参数不被上游模型接受（400 Invalid Argument）"
    if code in (500, 502, 503, 504) or "unavailable" in low or "overloaded" in low or "internal" in low:
        return f"Google 上游服务内部错误或暂时繁忙（HTTP {code}）"
    return f"上游调用异常（HTTP {code}）"


def extract_upstream_error(e: Exception) -> tuple[int, str]:
    """从上游异常里精准提取 (HTTP 状态码, 含中文诊断与完整 details 的清晰错误说明)。"""
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    status_str = str(getattr(e, "status", "") or "").strip()

    clean_msg = getattr(e, "message", None)
    if not isinstance(clean_msg, str) or not clean_msg.strip():
        raw = str(e)
        m = (
            re.search(r'"message"\s*:\s*"((?:[^"\\]|\\.)*)"', raw)
            or re.search(r"'message'\s*:\s*\"((?:[^\"\\]|\\.)*)\"", raw)
            or re.search(r"'message'\s*:\s*'((?:[^'\\]|\\.)*)'", raw)
        )
        clean_msg = m.group(1) if m else raw

    details_obj = getattr(e, "details", None)
    extra_detail_str = ""
    if details_obj:
        try:
            if isinstance(details_obj, dict):
                err_inner = details_obj.get("error") if isinstance(details_obj.get("error"), dict) else details_obj
                det_list = err_inner.get("details")
                if det_list:
                    extra_detail_str = f" | details={json.dumps(det_list, ensure_ascii=False)[:1200]}"
                else:
                    d_str = json.dumps(details_obj, ensure_ascii=False)
                    if d_str and str(clean_msg) not in d_str:
                        extra_detail_str = f" | 详情: {d_str[:1200]}"
            elif isinstance(details_obj, list):
                extra_detail_str = f" | details={json.dumps(details_obj, ensure_ascii=False)[:1200]}"
            else:
                d_str = str(details_obj).strip()
                if d_str and str(clean_msg) not in d_str:
                    extra_detail_str = f" | 详情: {d_str[:1200]}"
        except Exception:
            pass

    clean_msg = redact_sensitive_text(str(clean_msg).strip() + extra_detail_str, hide_projects=False)

    if not isinstance(code, int) or not (400 <= code <= 599):
        low = f"{type(e).__name__} {status_str} {clean_msg}".lower()
        if any(
            k in low
            for k in (
                "提示词阶段拦截", "block_reason", "静默过滤", "prohibited_content",
                "finish_reason=safety", "image_safety", "recitation", "blocklist",
            )
        ):
            code = 400
        elif any(
            k in low
            for k in (
                "只返回了思考过程", "返回了空内容", "返回了空对象", "未返回任何有效内容",
                "解码格式异常", "malformed_response", "malformed_function_call", "unexpected_tool_call",
            )
        ):
            code = 502
        elif "not found" in low or "404" in low:
            code = 404
        elif "permission" in low or "403" in low or "denied" in low:
            code = 403
        elif "unauthenticated" in low or "401" in low or "api_key_invalid" in low:
            code = 401
        elif "429" in low or "resource_exhausted" in low or "quota" in low or "too many requests" in low:
            code = 429
        elif "invalid" in low or "400" in low:
            code = 400
        elif "503" in low or "unavailable" in low or "overloaded" in low:
            code = 503
        elif any(
            k in low
            for k in (
                "remoteprotocolerror", "connecterror", "readerror", "writeerror",
                "proxyerror", "pooltimeout", "server disconnected", "connection reset", "502", "504",
            )
        ):
            code = 502
        else:
            code = 500

    diag = _diagnose_express_error(code, clean_msg, status_str)
    status_tag = f" [{status_str}]" if status_str and status_str not in clean_msg else ""
    formatted = f"【{diag}】{status_tag} {clean_msg}"
    return code, formatted


def extract_retry_after_seconds(err: Any, msg: str = "") -> Optional[float]:
    """从上游 429 / 503 异常响应头或 RetryInfo 中提取 Google 明确返回的短建议秒数。"""
    resp = getattr(err, "response", None)
    headers = getattr(resp, "headers", None) if resp is not None else getattr(err, "headers", None)
    if headers and hasattr(headers, "get"):
        ra = headers.get("retry-after") or headers.get("Retry-After")
        if ra is not None:
            try:
                val = float(str(ra).strip())
                if 0 < val <= 60:
                    return val
            except (TypeError, ValueError):
                pass

    raw_pool = f"{msg} {getattr(err, 'details', '')} {err}"
    for pat in (
        r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"',
        r"'retryDelay'\s*:\s*'(\d+(?:\.\d+)?)s'",
        r"retry\s+in\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)\b",
    ):
        m = re.search(pat, raw_pool, re.IGNORECASE)
        if m:
            try:
                val = float(m.group(1))
                if 0 < val <= 60:
                    return val
            except (TypeError, ValueError):
                pass
    return None


def _describe_empty_gemini_response(response_obj: Any, model_to_call: str) -> str:
    """当 Gemini 返回无有效正文的响应时，生成清晰的中文诊断详情（剥离项目/区域路径前缀）。"""
    short_model = str(model_to_call or "unknown").strip()
    if "/models/" in short_model:
        short_model = short_model.rsplit("/models/", 1)[-1]
    if response_obj is None:
        return f"模型 {short_model} 返回了空对象（None）。"

    pf = getattr(response_obj, "prompt_feedback", None)
    if pf and getattr(pf, "block_reason", None):
        br = getattr(pf.block_reason, "name", None) or str(pf.block_reason)
        br_msg = getattr(pf, "block_reason_message", "") or ""
        return f"请求被安全策略在提示词阶段拦截（block_reason={br} {br_msg}）。"

    candidates = getattr(response_obj, "candidates", None) or []
    if not candidates:
        return f"模型 {short_model} 未返回任何候选结果（candidates 为空，可能触发了静默过滤）。"

    cand = candidates[0]
    fr = getattr(cand, "finish_reason", None)
    fr_str = getattr(fr, "name", None) or str(fr or "未知")
    finish_msg = getattr(cand, "finish_message", None) or ""

    if any(r in fr_str.upper() for r in ("MALFORMED_RESPONSE", "MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL")):
        return f"模型 {short_model} 上游解码格式异常（finish_reason={fr_str} {finish_msg}）。"

    parts = getattr(getattr(cand, "content", None), "parts", None) or []
    thought_chars = 0
    for p in parts:
        if getattr(p, "thought", None) is True and getattr(p, "text", None):
            thought_chars += len(str(p.text))

    if thought_chars > 0:
        return (
            f"模型 {short_model} 只返回了思考过程（共 {thought_chars} 字）、未输出任何正文"
            f"（finish_reason={fr_str} {finish_msg}）。"
            "这通常是因为原生思考在高思考档位耗尽了输出额度或被截断，"
            "建议在控制台将「原生思考控制」设为「关闭原生思考」或调低思考档位。"
        )

    return (
        f"模型 {short_model} 返回了空内容（候选数={len(candidates)}，Parts数={len(parts)}，"
        f"finish_reason={fr_str} {finish_msg}）。"
    )


def is_retryable_exception(e: Exception) -> bool:
    """判断异常是否应按用户设置的最大次数进行退避重试。"""
    if getattr(e, "is_retryable", None) is True:
        return True
    if getattr(e, "is_retryable", None) is False and getattr(e, "is_auth_or_billing", None) is not None:
        return False

    if isinstance(e, ValueError):
        return False

    error_str = f"{type(e).__name__} {getattr(e, 'status', '')} {e}".lower()
    if any(
        k in error_str
        for k in (
            "提示词阶段拦截", "block_reason", "静默过滤", "prohibited_content",
            "finish_reason=safety", "image_safety", "blocklist",
            "只返回了思考过程", "返回了空内容", "返回了空对象",
        )
    ):
        return False

    if isinstance(e, (httpx.TransportError, httpx.TimeoutException, TimeoutError, ConnectionError)):
        return True

    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (429, 500, 502, 503, 504):
        return True
    err_code = getattr(e, "code", None) or getattr(e, "status_code", None)
    if err_code in (429, 500, 502, 503, 504):
        return True

    retry_keywords = (
        "429", "500", "502", "503", "504",
        "too many requests", "quota", "resource exhausted", "resource_exhausted", "rate limit",
        "internal", "backend error", "unavailable", "overloaded", "temporarily unavailable",
        "deadline_exceeded", "remoteprotocolerror", "connecterror", "readerror", "writeerror",
        "proxyerror", "pooltimeout", "server disconnected", "connection reset", "timed out", "timeout",
        "incomplete chunked read", "peer closed connection",
    )
    return any(k in error_str for k in retry_keywords)


def is_express_auth_or_billing_error(e: Exception, err_code: int) -> bool:
    """判断是否为单个 Express Key 的鉴权失效或所属项目欠费/无权限错误。"""
    if getattr(e, "is_auth_or_billing", None) is True:
        return True
    if isinstance(e, ValueError):
        return False
    low = f"{getattr(e, 'status', '')} {e}".lower()
    if err_code in (401, 403):
        return True
    return any(
        k in low
        for k in (
            "api_key_invalid", "api key not valid", "unauthenticated",
            "permission_denied", "requires billing", "billing to be enabled",
            "account_suspended", "consumer_invalid",
        )
    )


_LOCATION_NOT_SUPPORTED_RE = re.compile(
    r"location\b.{0,80}\b(?:is\s+)?not\s+(?:supported|available)",
    re.IGNORECASE,
)


def is_location_unsupported_error(err: Any) -> bool:
    """错误是否表明当前区域不支持目标模型或区域域名无效（可跳过并在进程内短期拉黑该区域）。"""
    e = str(err).lower()
    if ("not found" in e or "404" in e) and (
        "publisher model" in e or "projects/" in e or "locations/" in e
    ):
        return True
    if "invalid hostname" in e:
        return True
    if (
        "unsupported location" in e
        or "not available in location" in e
        or "not supported in location" in e
        or "not supported in region" in e
        or _LOCATION_NOT_SUPPORTED_RE.search(e)
    ):
        return True
    return False


def is_location_pin_failure(err: Any) -> bool:
    """错误是否像"钉定的 projects/locations 路径或区域域名不对"（而非模型参数或网络本身的问题）。"""
    if is_location_unsupported_error(err):
        return True
    e = str(err).lower()
    if "requires billing" in e or "billing to be enabled" in e:
        return True
    if ("permission_denied" in e or ("permission" in e and "denied" in e) or "403" in e) and "projects/" in e:
        return True
    return False


def _emit_credential_invalid_warning(target: dict, err_code: int, err_formatted: str) -> str:
    """当某个 Key 或 Cookie 发生 401/403/欠费时，打印醒目红色告警并返回附加给用户的更换提醒。"""
    if target.get("channel") == "express":
        rec = target.get("key_record") or {}
        idx_num = rec.get("index", 0) + 1
        masked = _mask_key_short(rec.get("key", ""))
        pid = rec.get("project_id") or "未绑定"
        warn_line = (
            f"🔴 [密钥失效提醒] 第 #{idx_num} 个 Express API Key（{masked} | 项目={pid}）"
            f"鉴权或计费失败（HTTP {err_code}），本轮请求已自动隔离并跳过该 Key！"
            f"👉 请及时前往控制台「通道与凭证」页检查、删除或更换该 Key！原因：{err_formatted[:400]}"
        )
        user_tip = f"\n\n👉 【凭证更换提醒】第 #{idx_num} 个 Express API Key（{masked}）已失效或所属项目未开计费，请及时到控制台「通道与凭证」页删除或更换！"
    else:
        warn_line = (
            f"🔴 [Cookie 失效提醒] {target.get('label', 'Studio Cookie 直连')} "
            f"鉴权或项目计费失败（HTTP {err_code}），本轮请求已自动隔离并跳过 Cookie 通道！"
            f"👉 请及时前往控制台「通道与凭证」页重新获取并更新 Google Cookie（或检查 Project ID）！原因：{err_formatted[:400]}"
        )
        user_tip = "\n\n👉 【凭证更换提醒】Studio Cookie 登录态已失效或项目无权限，请及时到控制台「通道与凭证」页更新 Cookie 或切换通道！"
    print(warn_line)
    return user_tip


_DEBUG_OPAQUE_KEYS = frozenset({
    "data",
    "thoughtSignature",
    "thought_signature",
    "continuation_token",
    "continuationToken",
})


def _compact_debug_str(text: str, head: int = 90, tail: int = 90, threshold: int = 220) -> str:
    if len(text) <= threshold:
        return text
    omitted = len(text) - head - tail
    return f"{text[:head]} …[已省略 {omitted} 字]… {text[-tail:]}"


def _compact_debug_obj(val: Any, _depth: int = 0) -> Any:
    """递归精简原始调试对象：去掉冗长 HTTP 头、折叠 Base64/签名、首尾节选长正文，完整保留尾部 finish_reason / usage_metadata / safety_ratings。"""
    if _depth > 8:
        return "<嵌套过深已省略>"
    if isinstance(val, dict):
        out: Dict[str, Any] = {}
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
    if isinstance(val, str):
        return _compact_debug_str(val)
    return val


def _summ_obj(obj: Any, width: int = 4000) -> str:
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

    def add(self, obj: Any):
        if not obj:
            return
        self.count += 1
        if len(self.head) < self.keep:
            self.head.append(_summ_obj(obj))
        else:
            self.tail.append(_summ_obj(obj))
            if len(self.tail) > self.keep:
                self.tail.pop(0)

    def dump(self) -> str:
        if self.count == 0:
            return "（上游未返回任何可解析的 JSON/候选对象）"
        lines = [f"共 {self.count} 个对象；首尾样本："]
        lines += [f"  ▸ {s}" for s in self.head]
        if self.tail:
            lines.append("  …")
            lines += [f"  ▸ {s}" for s in self.tail]
        return "\n".join(lines)

