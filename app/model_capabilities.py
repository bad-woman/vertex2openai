"""
模型能力矩阵（按家族识别 · Gemini 3.x / 4.x 及生图家族）

用于决定：
- 每个模型支持的思考档位（thinking_level）与合法档位白名单（3.7 及更新版本最低统一发送 low）
- 可用的采样参数集合（避免把已废弃的参数发给模型导致 400）
- 生图模型支持的宽高比与分辨率白名单
- 是否要求最后一条消息为 user（Gemini 3.x / 4.x 强制，否则 400 → 触发预填充兼容）
"""

import re
from typing import Any, Dict, Optional

from models import normalize_content_part
from model_loader import (
    get_cached_default_capabilities,
    get_cached_model_capability_override,
)

SAMPLING_KEYS = {
    "temperature", "top_p", "top_k",
    "presence_penalty", "frequency_penalty",
    "candidate_count", "seed", "stop_sequences", "max_output_tokens",
}

PENALTY_KEYS = {
    "presence_penalty", "frequency_penalty",
}

# 生图模型官方宽高比白名单（对照 Google Cloud generative-ai 官方文档精细区分）
_IMAGE_ARS_PRO = {
    "1:1", "3:2", "2:3", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9",
}
_IMAGE_ARS_FLASH = _IMAGE_ARS_PRO | {"1:4", "4:1", "1:8", "8:1"}
_IMAGE_ARS = _IMAGE_ARS_FLASH | {"9:21"}

_LEVEL_ORDER = ["minimal", "low", "medium", "high", "xhigh"]

# 3.6 及更早的非 Pro 机型支持 MINIMAL；3.7 及更新机型（含 4.x 全系）最低统一发送 LOW
_MINIMAL_MAX_VERSION = (3, 6)

# 内置兜底：当模型未在 vertexModels.json 分类能力表中声明时，识别已知支持 XHIGH 与 64K 一元输出的 Gemini 4 机型
_G4_XHIGH_FALLBACK_KEYWORDS = ("hydrogen", "neon")
_G4_64K_NONSTREAM_FALLBACK_KEYWORDS = ("hydrogen", "neon")
_G4_MAX_UNIFIED_TOKENS = 1_048_576


def _supports_minimal(major: int, minor: int, is_pro: bool) -> bool:
    if is_pro:
        return False
    return (major, minor) <= _MINIMAL_MAX_VERSION


def _clamp_level(level: str, levels: set) -> str:
    """把任意档位夹到该模型的合法档位集合内（优先向下就近取，向下没有再向上）。"""
    if not levels:
        return "low"
    if level in levels:
        return level
    try:
        idx = _LEVEL_ORDER.index(level)
    except ValueError:
        idx = _LEVEL_ORDER.index("high")
    for i in range(idx, -1, -1):
        if _LEVEL_ORDER[i] in levels:
            return _LEVEL_ORDER[i]
    for i in range(idx + 1, len(_LEVEL_ORDER)):
        if _LEVEL_ORDER[i] in levels:
            return _LEVEL_ORDER[i]
    return sorted(levels)[0]


def sort_levels(levels) -> list:
    known = [lv for lv in _LEVEL_ORDER if lv in levels]
    extra = sorted(lv for lv in levels if lv not in _LEVEL_ORDER)
    return known + extra


def _strip_known_suffixes(name: str) -> str:
    n = (name or "").strip().lower()
    if "/" in n:
        n = n.rsplit("/", 1)[-1]
    while True:
        changed = False
        for suf in ("-search", "-1k", "-2k", "-4k", "-512"):
            if n.endswith(suf):
                n = n[: -len(suf)]
                changed = True
        m_th = re.search(r"-think-(?:minimal|low|medium|high|xhigh|off|none)$", n)
        if m_th:
            n = n[: m_th.start()]
            changed = True
        if not changed:
            break
    return n


def has_search_suffix(model_name: str) -> bool:
    """检测模型名尾部后缀链中是否包含 -search（兼容 -search 与 -think-xxx 任意先后顺序）。"""
    n = (model_name or "").strip().lower()
    if "/" in n:
        n = n.rsplit("/", 1)[-1]
    while True:
        if n.endswith("-search"):
            return True
        changed = False
        for suf in ("-1k", "-2k", "-4k", "-512"):
            if n.endswith(suf):
                n = n[: -len(suf)]
                changed = True
        m_th = re.search(r"-think-(?:minimal|low|medium|high|xhigh|off|none)$", n)
        if m_th:
            n = n[: m_th.start()]
            changed = True
        if not changed:
            return False


def _temp_deprecated(name: str) -> bool:
    """自 Gemini 3.6 Flash 与 3.5 Flash-Lite 起（含 4.x 及更新模型），temperature/top_p/top_k 已废弃。"""
    n = name.lower()
    m = re.search(r"gemini-(\d+)(?:\.(\d+))?", n)
    if not m:
        return True
    major = int(m.group(1))
    minor = int(m.group(2) or 0)
    if major >= 4:
        return True
    if major == 3 and minor >= 6:
        return True
    if major == 3 and minor == 5 and "flash-lite" in n:
        return True
    return False


def _merge_capability_dict(profile: Dict[str, Any], ov: Dict[str, Any]) -> Dict[str, Any]:
    prof = dict(profile)
    if "family" in ov:
        prof["family"] = ov["family"]
    if "is_image" in ov:
        prof["is_image"] = ov["is_image"]
    if "thinking_levels" in ov:
        levels = {str(lv).strip().lower() for lv in ov["thinking_levels"] if str(lv).strip()}
        if levels:
            prof["thinking_levels"] = levels
    if "max_nonstream_output_tokens" in ov:
        prof["max_nonstream_output_tokens"] = ov["max_nonstream_output_tokens"]
    if "supports_search" in ov:
        prof["supports_search"] = ov["supports_search"]
    if "supports_stream_fc_args" in ov:
        prof["supports_stream_fc_args"] = ov["supports_stream_fc_args"]
    if "requires_user_last_turn" in ov:
        prof["requires_user_last_turn"] = ov["requires_user_last_turn"]
    if "image_sizes" in ov:
        prof["image_sizes"] = set(ov["image_sizes"])
    if "image_aspect_ratios" in ov:
        prof["image_aspect_ratios"] = set(ov["image_aspect_ratios"])
    if "express_locations" in ov:
        locs = [str(x).strip().lower() for x in ov["express_locations"] if str(x).strip()]
        if locs:
            prof["express_locations"] = locs
    if "sampling_deprecated" in ov and not prof.get("is_image"):
        allowed = set(prof.get("allowed_sampling", set()))
        if ov["sampling_deprecated"]:
            allowed -= {"temperature", "top_p", "top_k"}
            prof["sampling_advice"] = "deprecated"
        else:
            allowed |= {"temperature", "top_p", "top_k"}
            allowed.discard("candidate_count")
            prof["sampling_advice"] = "recommend_default"
        prof["allowed_sampling"] = allowed
    return prof


def _apply_config_capability_override(
    profile: Dict[str, Any],
    name: str,
    *,
    apply_default_template: bool = False,
) -> Dict[str, Any]:
    """将 vertexModels.json 中按分类或单模型声明的 capabilities 覆盖叠加到基础档案上。
    对于未带数字版本号且尚未在分类表中显式声明的新世代元素名模型，可应用顶层 default_capabilities 默认模板。
    """
    ov = get_cached_model_capability_override(name)
    if ov:
        return _merge_capability_dict(profile, ov)
    if apply_default_template:
        default_ov = get_cached_default_capabilities()
        if default_ov:
            return _merge_capability_dict(profile, default_ov)
    return profile


def get_profile(model_name: str) -> Dict[str, Any]:
    """返回给定模型的能力档案（优先以正则/家族推导为底，再叠加 vertexModels.json 分类能力声明）。"""
    raw = (model_name or "").lower()
    name = _strip_known_suffixes(raw)

    # ---- 生图模型 ----
    if "image" in name or "nano-banana" in name:
        m_img = re.search(r"gemini-(\d+)(?:\.(\d+))?", name)
        img_major = int(m_img.group(1)) if m_img else 3
        is_nano = "nano-banana" in name
        is_lite = "flash-lite" in name
        is_flash = "flash" in name
        if is_nano:
            sizes = {"1K", "2K", "4K"}
            thinking_levels = {"minimal", "medium", "high"}
            aspect_ratios = _IMAGE_ARS
        elif is_lite:
            sizes = {"1K"}
            thinking_levels = {"minimal", "high"}
            aspect_ratios = _IMAGE_ARS_FLASH
        elif is_flash:
            sizes = {"512", "1K", "2K", "4K"}
            thinking_levels = {"minimal", "high"}
            aspect_ratios = _IMAGE_ARS_FLASH
        else:
            sizes = {"1K", "2K", "4K"}
            thinking_levels = {"high"}
            aspect_ratios = _IMAGE_ARS_PRO
        if img_major < 3:
            img_thinking_kind = None
            thinking_levels = set()
        else:
            img_thinking_kind = "level"
        profile = {
            "family": "image",
            "is_image": True,
            "thinking_kind": img_thinking_kind,
            "thinking_levels": thinking_levels,
            "default_level": None,
            "allowed_sampling": set(),
            "image_aspect_ratios": aspect_ratios,
            "image_sizes": sizes,
            "supports_search": True,
            "supports_stream_fc_args": False,
            "max_nonstream_output_tokens": None,
            "requires_user_last_turn": True,
            "express_locations": None,
        }
        return _apply_config_capability_override(profile, name)

    # ---- 文本 / 多模态（老版带数字 2.x/3.x/4.x 与新版无数字元素名模型）----
    m = re.search(r"gemini-(\d+)(?:\.(\d+))?", name)
    is_unnumbered_modern = (m is None)
    major = int(m.group(1)) if m else 4
    minor = int(m.group(2)) if (m and m.group(2)) else 0
    is_pro = bool(re.search(r"(?:^|-)pro(?:$|-)", name))
    family = f"g{major}"

    if is_unnumbered_modern:
        # 无数字版本号的新世代模型（如 gemini-helium 及后续元素名机型）：默认开放五档思考与 64K 一元上限
        thinking_kind = "level"
        levels = {"minimal", "low", "medium", "high", "xhigh"}
    elif major < 3:
        # Gemini 2.x 不支持 3.x/4.x 的 thinking_level：2.5 仅透传 include_thoughts，更早版本不下发 thinking_config
        thinking_kind = "toggle" if (major == 2 and minor >= 5) else None
        levels = set()
    else:
        thinking_kind = "level"
        levels = {"low", "medium", "high"}
        # 内置兜底：4-hydrogen / 4-neon 支持 xhigh；4-argon / 4-carbon 等保持在 high 内（也可由 vertexModels.json 分类覆盖）
        if major >= 4 and any(k in name for k in _G4_XHIGH_FALLBACK_KEYWORDS):
            levels = levels | {"xhigh"}
        if _supports_minimal(major, minor, is_pro):
            levels = levels | {"minimal"}

    allowed = set(SAMPLING_KEYS)
    allowed.discard("candidate_count")
    allowed -= PENALTY_KEYS
    temp_dep = _temp_deprecated(name)
    if temp_dep:
        allowed -= {"temperature", "top_p", "top_k"}
    supports_sfc = bool(major >= 3 and not (major == 3 and minor == 1 and "flash-lite" in name))
    max_nonstream_tokens: Optional[int] = None
    if is_unnumbered_modern:
        max_nonstream_tokens = 65536
    elif major >= 4:
        max_nonstream_tokens = (
            65536 if any(k in name for k in _G4_64K_NONSTREAM_FALLBACK_KEYWORDS) else 32768
        )
    profile = {
        "family": family,
        "is_image": False,
        "thinking_kind": thinking_kind,
        "thinking_levels": levels,
        # default_level=None：选「自动」档位时不强塞猜测档位，直接交由 Google 上游采用官方原生默认思考强度
        "default_level": None,
        "allowed_sampling": allowed,
        "sampling_advice": "deprecated" if temp_dep else "recommend_default",
        "supports_search": True,
        "supports_stream_fc_args": supports_sfc,
        "max_nonstream_output_tokens": max_nonstream_tokens,
        "max_output_tokens": (_G4_MAX_UNIFIED_TOKENS if major >= 4 else None),
        "requires_user_last_turn": True,
        "express_locations": None,
    }
    return _apply_config_capability_override(
        profile,
        name,
        apply_default_template=is_unnumbered_modern,
    )


_EFFORT_ALIASES = {
    "min": "minimal", "minimal": "minimal",
    "low": "low", "medium": "medium", "med": "medium",
    "high": "high",
    "xhigh": "xhigh", "x-high": "xhigh", "very_high": "xhigh", "max": "xhigh",
    "none": "off", "off": "off",
}


def _norm_effort(e: Optional[str]) -> Optional[str]:
    if not isinstance(e, str):
        return None
    s = e.strip().lower()
    if not s or s == "auto":
        return None
    return _EFFORT_ALIASES.get(s, s)


def _effort(request: Any) -> Optional[str]:
    e = getattr(request, "reasoning_effort", None)
    extra = getattr(request, "model_extra", None) or {}
    if not e:
        e = extra.get("reasoning_effort")
    if not e:
        reasoning = getattr(request, "reasoning", None) or extra.get("reasoning")
        if isinstance(reasoning, dict):
            e = reasoning.get("effort")
    return _norm_effort(e)


def _inline_model_think_suffix(model_name: str) -> Optional[str]:
    m = re.search(r"-think-(minimal|low|medium|high|xhigh|off|none)$", (model_name or "").strip().lower())
    return _norm_effort(m.group(1)) if m else None


def _extra(request: Any, key: str) -> Any:
    v = getattr(request, key, None)
    if v is None and getattr(request, "model_extra", None):
        v = request.model_extra.get(key)
    return v


def resolve_thinking(model_name: str, request: Any, settings: Dict[str, Any],
                     prefill_active: bool = False) -> Dict[str, Any]:
    """计算思考配置：
    - 压制思考 / 关闭原生思考：自动压到该模型支持的最低合法档位（<=3.6 非 Pro 为 minimal，3.7+ 及 4.x 全系为 low）；
    - 客户端或控制台显式指定了档位（或带 -think-xxx 后缀）：夹到合法档位集合后下发；
    - 自动模式（未压制且未显式指定档位）：不传 thinking_level，直接采用 Google 上游官方原生默认思考强度。
    """
    prof = get_profile(model_name)
    if prof["thinking_kind"] is None:
        return {"mode": None}

    settings = settings or {}
    mode = settings.get("native_thinking_mode")
    if mode not in ("request", "off", "console"):
        mode = "request"

    inline_lv = _inline_model_think_suffix(model_name)
    suppress = bool(
        mode == "off"
        or inline_lv == "off"
        or (prefill_active and settings.get("prefill_suppress_thinking", True) and mode != "console")
    )
    ignore_client = bool(suppress or mode == "console")

    req_effort = None if ignore_client else (_effort(request) or inline_lv)
    include_thoughts = not suppress

    if prof["thinking_kind"] == "toggle":
        return {"mode": "toggle", "level": None, "include_thoughts": include_thoughts}

    levels = prof["thinking_levels"]
    if suppress:
        return {
            "mode": "level",
            "level": _clamp_level("minimal", levels),
            "include_thoughts": False,
        }

    explicit_level = req_effort or (settings.get("thinking_g3_level") or "").strip().lower() or None
    if explicit_level:
        if explicit_level in ("off", "none"):
            explicit_level = "minimal"
        return {"mode": "level", "level": _clamp_level(explicit_level, levels), "include_thoughts": include_thoughts}

    return {"mode": "level", "level": None, "include_thoughts": include_thoughts}


def apply_sampling_policy(profile: Dict[str, Any], settings: Dict[str, Any]) -> Dict[str, Any]:
    policy = str(settings.get("sampling_policy", "auto") or "auto").lower()
    if policy not in ("deprecated", "allowed") or profile.get("is_image"):
        return profile
    prof = dict(profile)
    allowed = set(prof.get("allowed_sampling", set()))
    if policy == "deprecated":
        allowed -= {"temperature", "top_p", "top_k"}
        prof["sampling_advice"] = "deprecated"
    else:
        allowed |= {"temperature", "top_p", "top_k"}
        allowed.discard("candidate_count")
        prof["sampling_advice"] = "recommend_default"
    prof["allowed_sampling"] = allowed
    return prof


def sanitize_sampling(config: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    allowed = profile.get("allowed_sampling", set())
    for key in list(config.keys()):
        if key in SAMPLING_KEYS and key not in allowed:
            config.pop(key, None)
    return config


def resolve_image_size(model_name: str, request: Any, settings: Dict[str, Any]) -> Optional[str]:
    prof = get_profile(model_name)
    if not prof["is_image"]:
        return None
    sizes = prof["image_sizes"]
    settings = settings or {}
    raw = _extra(request, "image_size") or settings.get("image_size") or "1K"
    size = str(raw).upper().replace("0.5K", "512").replace("512PX", "512")
    if size in sizes:
        return size
    ladder = ["512", "1K", "2K", "4K"]
    idx = ladder.index(size) if size in ladder else len(ladder) - 1
    for i in range(idx, -1, -1):
        if ladder[i] in sizes:
            return ladder[i]
    for i in range(idx + 1, len(ladder)):
        if ladder[i] in sizes:
            return ladder[i]
    return "1K"


def _prompt_aspect_ratio(request: Any) -> Optional[str]:
    try:
        for msg in reversed(request.messages):
            if getattr(msg, "role", None) != "user":
                continue
            c = msg.content
            content = ""
            if isinstance(c, str):
                content = c
            elif isinstance(c, list):
                parts = [normalize_content_part(p) for p in c]
                content = " ".join(
                    p.get("text", "") for p in parts
                    if isinstance(p, dict) and p.get("type") == "text"
                )
            m = re.search(r"(?i)--ar\s*(\d+[:：]\d+)", content) or re.search(r"\b(\d+[:：]\d+)\b", content)
            return m.group(1) if m else None
    except Exception:
        return None
    return None


def resolve_aspect_ratio(model_name: str, request: Any, settings: Dict[str, Any]) -> Optional[str]:
    prof = get_profile(model_name)
    if not prof["is_image"]:
        return None
    settings = settings or {}
    raw = _extra(request, "aspect_ratio") or _extra(request, "ar")
    if not raw:
        size_param = _extra(request, "size")
        if isinstance(size_param, str):
            if size_param == "1024x1024":
                raw = "1:1"
            elif size_param == "1024x768":
                raw = "4:3"
            elif size_param == "768x1024":
                raw = "3:4"
            elif ":" in size_param:
                raw = size_param
    if not raw:
        raw = _prompt_aspect_ratio(request)
    if not raw:
        raw = settings.get("image_aspect_ratio") or None
    return validate_aspect_ratio(model_name, raw)


def validate_aspect_ratio(model_name: str, ar: Optional[str]) -> Optional[str]:
    if not ar:
        return None
    prof = get_profile(model_name)
    if not prof["is_image"]:
        return None
    norm = str(ar).replace("：", ":").strip()
    return norm if norm in prof["image_aspect_ratios"] else None


def clamp_max_output_tokens(
    model_name: str,
    max_tokens: Any,
    is_real_stream: bool,
    *,
    sdk_auto_continuation: bool = False,
) -> Optional[int]:
    """按模型家族、传输模式与自动续写能力安全夹紧 max_output_tokens：
    - 统一上界保护：Gemini 4 全系输入+输出共享 1,048,576 上限，超过直接 400，因此始终夹紧至 1,048,576；
    - Express SDK（google-genai >= 2.30.1，sdk_auto_continuation=True）：无论真流式、假流式还是非流式，
      SDK 均默认自动串联 continuation_token（含 Carbon/Argon 非流式自动串 32K 分段），不再把一元上限砍死在 32K/64K；
    - Cookie 私有协议或不支持自动续写的旧版 SDK（sdk_auto_continuation=False）：
      非流式/假流式仍按模型单段上限夹紧（neon/hydrogen 64K、carbon/argon 32K），防止裸请求未续写提前截断。
    """
    if max_tokens is None:
        return None
    try:
        val = int(max_tokens)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None
    prof = get_profile(model_name)
    hard_cap = prof.get("max_output_tokens")
    if isinstance(hard_cap, int) and val > hard_cap:
        val = hard_cap
    if not is_real_stream and not sdk_auto_continuation:
        cap = prof.get("max_nonstream_output_tokens")
        if isinstance(cap, int) and val > cap:
            val = cap
    return val


def capabilities_summary(model_name: str, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    prof = get_profile(model_name)
    if settings:
        prof = apply_sampling_policy(prof, settings)
    thinking: Dict[str, Any] = {"kind": prof["thinking_kind"]}
    if prof["thinking_kind"] == "level":
        thinking["levels"] = sort_levels(prof["thinking_levels"])
    return {
        "family": prof["family"],
        "is_image": prof["is_image"],
        "thinking": thinking,
        "sampling": sorted(prof["allowed_sampling"]),
        "sampling_advice": prof.get("sampling_advice"),
        "image_aspect_ratios": sorted(prof.get("image_aspect_ratios", set())),
        "image_sizes": sorted(prof.get("image_sizes", set())),
        "supports_search": prof["supports_search"],
        "max_nonstream_output_tokens": prof.get("max_nonstream_output_tokens"),
        "express_locations": prof.get("express_locations"),
    }
