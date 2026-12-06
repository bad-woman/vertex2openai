from typing import Optional
import ssl
import httpx
from google.genai import types
import config as app_config

try:
    import aiohttp  # noqa: F401
    _HAS_AIOHTTP = True
except ImportError:
    _HAS_AIOHTTP = False

# Google GenAI SDK 的 HttpOptions.timeout 单位为毫秒（1_800_000 ms = 30 分钟），
# 同时通过 X-Server-Timeout 透传给 Google 上游，防止长文写作与深思考在 10 分钟处被掐断。
DEFAULT_TIMEOUT_MS = 1_800_000
DEFAULT_HTTPX_TIMEOUT = httpx.Timeout(connect=30.0, read=1800.0, write=30.0, pool=10.0)

PRIORITY_PAYGO_HEADERS = {
    "X-Vertex-AI-LLM-Request-Type": "shared",
    "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
}


def should_use_priority_paygo(model_path: str) -> bool:
    """Priority PayGo 仅对已明确钉定到 global 的模型资源路径生效。"""
    return "/locations/global/" in str(model_path or "")


def get_http_options(
    base_url: Optional[str] = None,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    *,
    priority_paygo: bool = False,
) -> types.HttpOptions:
    """构造 google-genai HTTP 选项：长思考超时、禁静默重试、Priority PayGo 请求头、代理、自定义证书、base_url。"""
    client_args = {"timeout": DEFAULT_HTTPX_TIMEOUT}
    if app_config.PROXY_URL:
        client_args["proxy"] = app_config.PROXY_URL
    if app_config.SSL_CERT_FILE:
        client_args["verify"] = app_config.SSL_CERT_FILE

    if _HAS_AIOHTTP:
        # aiohttp 模式下 async_client_args 会直接解包传给 ClientSession.request()，
        # 超时已由顶层 HttpOptions.timeout 控制，不能重复传 timeout。
        async_client_args = {}
        if app_config.PROXY_URL:
            async_client_args["proxy"] = app_config.PROXY_URL
        if app_config.SSL_CERT_FILE:
            async_client_args["ssl"] = ssl.create_default_context(cafile=app_config.SSL_CERT_FILE)
    else:
        async_client_args = dict(client_args)

    options = {
        "timeout": timeout_ms,
        "retry_options": types.HttpRetryOptions(attempts=1),
        "client_args": client_args,
        "async_client_args": async_client_args,
    }
    if priority_paygo:
        options["headers"] = dict(PRIORITY_PAYGO_HEADERS)
    resolved_base_url = base_url or (app_config.VERTEX_BASE_URL or None)
    if resolved_base_url:
        options["base_url"] = resolved_base_url

    return types.HttpOptions(**options)
