"""
Gemini 生成参数配置、思考退档兼容、出站调试报告、工具调用流聚合与 OpenAI SSE 帧转换工具模块。

从原 api_helpers.py 精准拆离，api_helpers.py 保留同名兼容导出以确保所有既有调用方零破坏。
"""

import asyncio
import json
import math
import time
from typing import Any, Dict, List, Optional

from google.genai import types

import config as app_config
import model_capabilities as mc
from message_processing import (
    PrefillDeduper,
    _create_safety_ratings_html,
    strip_prefill_overlap,
)
from models import OpenAIRequest
from runtime_state import app_state
from synthetic_wrapper import (
    _BUILTIN_SEARCH_NAMES,
    extract_synthetic_content,
    is_builtin_search_tool,
)


def _strip_json_schema_meta(node: Any) -> Any:
    """递归移除 JSON Schema 中的 $schema 元字段（保留 properties 字典内用户定义的同名属性键）。"""
    if isinstance(node, list):
        return [_strip_json_schema_meta(item) for item in node]
    if not isinstance(node, dict):
        return node
    out: Dict[str, Any] = {}
    for k, v in node.items():
        if k == "$schema":
            continue
        if k == "properties" and isinstance(v, dict):
            out[k] = {pk: _strip_json_schema_meta(pv) for pk, pv in v.items()}
        else:
            out[k] = _strip_json_schema_meta(v)
    return out


def _sdk_supports_params_json_schema() -> bool:
    try:
        fields = getattr(types.FunctionDeclaration, "model_fields", None) or {}
        if "parameters_json_schema" in fields:
            return True
        ann = getattr(types.FunctionDeclaration, "__annotations__", None) or {}
        return "parameters_json_schema" in ann
    except Exception:
        return False


_USE_PARAMS_JSON_SCHEMA = _sdk_supports_params_json_schema()


def _sdk_supports_response_json_schema() -> bool:
    try:
        fields = getattr(types.GenerateContentConfig, "model_fields", None) or {}
        if "response_json_schema" in fields:
            return True
        ann = getattr(types.GenerateContentConfig, "__annotations__", None) or {}
        return "response_json_schema" in ann
    except Exception:
        return False


_USE_RESPONSE_JSON_SCHEMA = _sdk_supports_response_json_schema()


def _sdk_supports_auto_continuation() -> bool:
    try:
        fields = getattr(types.GenerateContentConfig, "model_fields", None) or {}
        if "automatic_continuation" in fields:
            return True
        ann = getattr(types.GenerateContentConfig, "__annotations__", None) or {}
        return "automatic_continuation" in ann
    except Exception:
        return False


_SDK_SUPPORTS_AUTO_CONTINUATION = _sdk_supports_auto_continuation()


def adapt_unsupported_thinking_config(cfg: Any, err: Any) -> Optional[dict]:
    """当未知或未收录模型报 400 不支持当前 thinking_level / thinking_config 时自动降档或剥离：
    - 若当前为边界档位 MINIMAL / XHIGH，优先向内退一档（MINIMAL → LOW，XHIGH → HIGH）以便立即重试；
    - 若仍不支持 thinking_level，则剥离 thinking_level 交由上游采用原生默认档；
    - 若模型完全不支持 thinking_config，则整块剥离。
    """
    if not isinstance(cfg, dict) or not cfg.get("thinking_config"):
        return None
    low = str(err or "").lower()
    is_lvl_err = any(
        k in low
        for k in (
            "thinking_level is not supported",
            "thinking level is not supported",
            'unknown name "thinkinglevel"',
            "thinkinglevel",
            "thinking_level",
            "thinking level",
        )
    ) or (
        ("minimal" in low or "xhigh" in low)
        and "thinking" in low
        and any(w in low for w in ("not supported", "unsupported", "invalid"))
    )
    is_tk_err = is_lvl_err or any(
        k in low
        for k in (
            "thinking is not supported",
            "thinking_config is not supported",
            "thinkingconfig is not supported",
            "does not support thinking",
        )
    )
    if not is_tk_err:
        return None
    new_cfg = dict(cfg)
    tk_old = new_cfg.get("thinking_config")
    if is_lvl_err and isinstance(tk_old, dict) and "thinking_level" in tk_old:
        cur_lv = str(tk_old.get("thinking_level") or "").strip().upper()
        tk_new = dict(tk_old)
        if cur_lv == "MINIMAL":
            tk_new["thinking_level"] = "LOW"
            new_cfg["thinking_config"] = tk_new
            return new_cfg
        if cur_lv == "XHIGH":
            tk_new["thinking_level"] = "HIGH"
            new_cfg["thinking_config"] = tk_new
            return new_cfg
        tk_new.pop("thinking_level", None)
        if tk_new:
            new_cfg["thinking_config"] = tk_new
        else:
            new_cfg.pop("thinking_config", None)
    else:
        new_cfg.pop("thinking_config", None)
    return new_cfg


def _safety_score_enabled() -> bool:
    try:
        return bool(app_state.get_setting("safety_score", app_config.SAFETY_SCORE))
    except Exception:
        return bool(app_config.SAFETY_SCORE)



def create_generation_config(request: OpenAIRequest) -> Dict[str, Any]:
    config: Dict[str, Any] = {}

    system_texts = []
    for msg in request.messages:
        if msg.role in ("system", "developer") and msg.content:
            if isinstance(msg.content, str):
                system_texts.append(msg.content)
            elif isinstance(msg.content, list):
                for part in msg.content:
                    if isinstance(part, dict) and part.get("type") == "text":
                        system_texts.append(part.get("text", ""))
                    elif hasattr(part, "text") and isinstance(part.text, str):
                        system_texts.append(part.text)

    if system_texts:
        _is_image_name = mc.get_profile(request.model)["is_image"]
        _allow_sys = (not _is_image_name) or bool(
            app_state.get_setting("image_system_instruction", False))
        if _allow_sys:
            config["system_instruction"] = "\n".join(system_texts)

    if request.temperature is not None:
        config["temperature"] = request.temperature
    if request.max_tokens is not None:
        config["max_output_tokens"] = request.max_tokens
    elif getattr(request, "max_completion_tokens", None) is not None:
        config["max_output_tokens"] = request.max_completion_tokens

    if request.top_p is not None:
        config["top_p"] = request.top_p
    if request.top_k is not None:
        config["top_k"] = request.top_k
    if request.stop is not None:
        config["stop_sequences"] = [request.stop] if isinstance(request.stop, str) else list(request.stop)
    if request.seed is not None:
        config["seed"] = request.seed
    if request.n is not None:
        config["candidate_count"] = request.n

    for _pk in ("presence_penalty", "frequency_penalty"):
        _pv = getattr(request, _pk, None)
        if _pv:
            if app_state.get_setting("debug_outbound", False):
                print(f"🔎 [出站调试] 已剥离 {_pk}={_pv}：新版 Gemini 不接受非零惩罚参数，该值不会发给 Google。")

    _logprobs = getattr(request, "logprobs", None)
    _top_logprobs = getattr(request, "top_logprobs", None)
    if getattr(request, "response_logprobs", None) is not None:
        config["response_logprobs"] = request.response_logprobs
    if isinstance(_logprobs, bool):
        if _logprobs:
            config["response_logprobs"] = True
            config["logprobs"] = _top_logprobs if isinstance(_top_logprobs, int) else 1
    elif isinstance(_logprobs, int):
        config["logprobs"] = _logprobs
    elif isinstance(_top_logprobs, int):
        config["logprobs"] = _top_logprobs

    if getattr(request, "response_format", None) is not None:
        fmt = request.response_format
        fmt_type = fmt.get("type", "") if isinstance(fmt, dict) else getattr(fmt, "type", "")
        if fmt_type == "json_object":
            config["response_mime_type"] = "application/json"
        elif fmt_type == "json_schema":
            config["response_mime_type"] = "application/json"
            json_schema_obj = fmt.get("json_schema") if isinstance(fmt, dict) else getattr(fmt, "json_schema", None)
            schema = None
            if isinstance(json_schema_obj, dict):
                schema = json_schema_obj.get("schema")
            if isinstance(schema, dict):
                schema = _strip_json_schema_meta(schema)
                if _USE_RESPONSE_JSON_SCHEMA:
                    config["response_json_schema"] = schema
                else:
                    config["response_schema"] = schema

    safety_threshold = "BLOCK_NONE"

    config["safety_settings"] = [
        types.SafetySetting(category="HARM_CATEGORY_HATE_SPEECH", threshold=safety_threshold),
        types.SafetySetting(category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold=safety_threshold),
        types.SafetySetting(category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold=safety_threshold),
        types.SafetySetting(category="HARM_CATEGORY_HARASSMENT", threshold=safety_threshold),
        types.SafetySetting(category="HARM_CATEGORY_JAILBREAK", threshold=safety_threshold)
    ]

    settings = app_state.get_effective_settings(request.model)
    profile = mc.apply_sampling_policy(mc.get_profile(request.model), settings)
    is_image_model = profile["is_image"]

    function_declarations = []
    declared_search = False
    for tool in (request.tools or []):
        if not isinstance(tool, dict):
            continue
        t_type = str(tool.get("type") or "").strip().lower().replace("-", "_")
        func_data = tool.get("function") if isinstance(tool.get("function"), dict) else None
        if func_data is not None:
            fn_name = str(func_data.get("name") or "").strip()
        elif "function" not in tool and tool.get("name"):
            func_data = tool
            fn_name = str(tool.get("name") or "").strip()
        else:
            fn_name = ""

        if is_builtin_search_tool(tool):
            declared_search = True
            continue
        if func_data is not None and fn_name and (t_type in ("", "function") or "function" in tool or "parameters" in tool):
            declaration = {
                "name": fn_name,
                "description": func_data.get("description"),
            }
            parameters = func_data.get("parameters")
            if isinstance(parameters, dict):
                parameters = _strip_json_schema_meta(parameters)
                if not parameters:
                    parameters = {"type": "object", "properties": {}}
            if parameters is not None:
                if _USE_PARAMS_JSON_SCHEMA:
                    declaration["parameters_json_schema"] = parameters
                else:
                    # 旧版 OpenAPI Schema 对无参 OBJECT 要求省略 parameters，避免空 properties 触发 400
                    if isinstance(parameters, dict) and not parameters.get("properties") and str(parameters.get("type", "")).lower() == "object":
                        pass
                    else:
                        declaration["parameters"] = parameters
            declaration = {k: v for k, v in declaration.items() if v is not None}
            function_declarations.append(declaration)

    choice = request.tool_choice
    _tools_disabled = isinstance(choice, str) and choice.lower() == "none"
    _choice_name = ""
    if isinstance(choice, dict):
        _choice_fn = choice.get("function") if isinstance(choice.get("function"), dict) else {}
        _choice_name = str(_choice_fn.get("name") or choice.get("name") or "").strip()
    _declared_custom_names = {d["name"] for d in function_declarations}
    _forced_search = bool(
        _choice_name
        and _choice_name not in _declared_custom_names
        and _choice_name.lower().replace("-", "_") in _BUILTIN_SEARCH_NAMES
    )

    tools_list = []
    active_function_names: list[str] = []
    if is_image_model:
        config["response_modalities"] = ["TEXT", "IMAGE"]

        if "nano-banana" in (request.model or "").lower():
            config["safety_settings"].extend([
                types.SafetySetting(category="HARM_CATEGORY_IMAGE_HATE", threshold="OFF"),
                types.SafetySetting(category="HARM_CATEGORY_IMAGE_DANGEROUS_CONTENT", threshold="OFF"),
                types.SafetySetting(category="HARM_CATEGORY_IMAGE_HARASSMENT", threshold="OFF"),
                types.SafetySetting(category="HARM_CATEGORY_IMAGE_SEXUALLY_EXPLICIT", threshold="OFF"),
            ])
            config["media_resolution"] = types.MediaResolution.MEDIA_RESOLUTION_HIGH

        target_ar = mc.resolve_aspect_ratio(request.model, request, settings)
        image_size = mc.resolve_image_size(request.model, request, settings)
        image_config_args = {"image_size": image_size}
        if target_ar:
            image_config_args["aspect_ratio"] = target_ar

        config["image_config"] = types.ImageConfig(**image_config_args)
        if (declared_search or _forced_search) and not _tools_disabled and profile.get("supports_search"):
            tools_list = [{"google_search": {}}]

        for key in ["response_mime_type", "response_schema", "response_json_schema", "response_logprobs", "logprobs"]:
            config.pop(key, None)
    else:
        if not _tools_disabled and _forced_search and profile.get("supports_search"):
            tools_list.append({"google_search": {}})
        elif function_declarations:
            tools_list.append({"function_declarations": function_declarations})
            active_function_names = [d["name"] for d in function_declarations]
        elif not _tools_disabled and declared_search and profile.get("supports_search"):
            tools_list.append({"google_search": {}})

    mc.sanitize_sampling(config, profile)

    if config.get("max_output_tokens") is not None and not is_image_model:
        _fake_on = bool(app_state.get_setting("fake_streaming", app_config.FAKE_STREAMING_ENABLED))
        _is_real_stream = bool(getattr(request, "stream", False) and not _fake_on)
        _clamped_max = mc.clamp_max_output_tokens(
            request.model or "",
            config["max_output_tokens"],
            is_real_stream=_is_real_stream,
            sdk_auto_continuation=_SDK_SUPPORTS_AUTO_CONTINUATION,
        )
        if _clamped_max is not None:
            config["max_output_tokens"] = _clamped_max
        else:
            config.pop("max_output_tokens", None)

    if tools_list:
        config["tools"] = tools_list

    tool_config = None
    # 仅在实际下发了 function_declarations 时才允许附带 function_calling_config，避免空 tools / 纯内置搜索触发 400
    if not is_image_model and active_function_names:
        mode = None
        allowed_functions = None
        if isinstance(choice, str):
            c_low = choice.lower()
            if c_low == "none":
                mode = "NONE"
            elif c_low == "auto":
                mode = "AUTO"
            elif c_low == "required":
                mode = "ANY"
        elif isinstance(choice, dict):
            if _choice_name and _choice_name in active_function_names:
                mode = "ANY"
                allowed_functions = [_choice_name]
            elif _choice_name and not _forced_search:
                mode = "AUTO"
        if mode:
            config_dict = {"mode": mode}
            if allowed_functions:
                config_dict["allowed_function_names"] = allowed_functions
            tool_config = {"function_calling_config": config_dict}

    if tool_config:
        config["tool_config"] = tool_config

    return config


def extract_gemini_chunk_debug_dict(chunk: Any) -> dict:
    """提取 Google GenAI SDK 返回对象（GenerateContentResponse/Chunk）的关键诊断字典。"""
    if chunk is None:
        return {}
    if isinstance(chunk, dict):
        return chunk
    if hasattr(chunk, "model_dump"):
        try:
            return chunk.model_dump(exclude_none=True, mode="json")
        except Exception:
            pass
    if hasattr(chunk, "to_json_dict"):
        try:
            return chunk.to_json_dict()
        except Exception:
            pass

    out: Dict[str, Any] = {}
    candidates = getattr(chunk, "candidates", None)
    if candidates and isinstance(candidates, (list, tuple)):
        cand_list = []
        for cand in candidates:
            c_dict: Dict[str, Any] = {
                "index": getattr(cand, "index", 0),
                "finishReason": str(getattr(cand, "finish_reason", "") or ""),
            }
            content = getattr(cand, "content", None)
            if content:
                c_dict["role"] = getattr(content, "role", "model")
                parts = getattr(content, "parts", None) or []
                part_list = []
                for p in parts:
                    p_dict: Dict[str, Any] = {}
                    if getattr(p, "thought", None) is True:
                        p_dict["thought"] = True
                    text_v = getattr(p, "text", None)
                    if text_v is not None:
                        p_dict["text"] = str(text_v)
                    fc = getattr(p, "function_call", None)
                    if fc is not None:
                        fc_args = getattr(fc, "args", {}) or {}
                        if hasattr(fc_args, "model_dump"):
                            try:
                                fc_args = fc_args.model_dump()
                            except Exception:
                                pass
                        p_dict["functionCall"] = {
                            "name": getattr(fc, "name", ""),
                            "args": fc_args,
                        }
                    sig = getattr(p, "thought_signature", None)
                    if sig:
                        p_dict["thoughtSignature"] = "<长Base64已省略>" if len(str(sig)) > 30 else str(sig)
                    inline = getattr(p, "inline_data", None)
                    if inline:
                        p_dict["inlineData"] = {"mimeType": getattr(inline, "mime_type", "")}
                    part_list.append(p_dict)
                c_dict["parts"] = part_list
            sr = getattr(cand, "safety_ratings", None)
            if sr:
                c_dict["safetyRatings"] = [str(r) for r in sr]
            cand_list.append(c_dict)
        out["candidates"] = cand_list

    pf = getattr(chunk, "prompt_feedback", None)
    if pf:
        br = getattr(pf, "block_reason", None)
        if br:
            out["promptFeedback"] = {"blockReason": str(br)}

    um = getattr(chunk, "usage_metadata", None)
    if um:
        out["usageMetadata"] = {
            "promptTokenCount": getattr(um, "prompt_token_count", 0),
            "cachedContentTokenCount": getattr(um, "cached_content_token_count", 0),
            "thoughtsTokenCount": getattr(um, "thoughts_token_count", 0),
            "candidatesTokenCount": getattr(um, "candidates_token_count", 0),
            "totalTokenCount": getattr(um, "total_token_count", 0),
        }
    return out


def _format_preview(text: str, max_chars: int = 150) -> str:
    s = (text or "").replace("\r\n", "\\n").replace("\n", "\\n").replace("\t", "\\t")
    if len(s) <= max_chars:
        return s
    half = max(10, (max_chars - 3) // 2)
    return s[:half] + "..." + s[-half:]


def _plain_text_preview(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for p in content:
            if isinstance(p, str):
                out.append(p)
            elif isinstance(p, dict):
                if p.get("type") == "text":
                    out.append(p.get("text", ""))
            elif hasattr(p, "text"):
                out.append(getattr(p, "text", "") or "")
        return "\n".join(out)
    return str(content)


def print_outbound_debug_report(
    channel: str,
    model_name: str,
    gen_config_dict: dict,
    messages: list,
    prefill_text: str = "",
) -> None:
    """输出详尽、结构化的出站参数与提示词断点诊断日志。"""
    if not app_state.get_setting("debug_outbound", False):
        return

    num_msgs = len(messages) if messages else 0
    lines = [f"🔎 [出站调试 - {channel}] 模型={model_name} | 上下文消息共 {num_msgs} 轮"]

    # 1. 采样与生成核心参数
    cfg_items = []
    for k in ("temperature", "top_p", "top_k", "max_output_tokens", "candidate_count", "seed"):
        v = gen_config_dict.get(k)
        if v is not None:
            cfg_items.append(f"{k}={v}")
    tk = gen_config_dict.get("thinking_config")
    if tk:
        if isinstance(tk, dict):
            cfg_items.append(f"thinking_config={json.dumps(tk, ensure_ascii=False)}")
        else:
            cfg_items.append(f"thinking_config={tk}")
    if cfg_items:
        lines.append(f"  ⚙️ 生成配置: {', '.join(cfg_items)}")

    # 2. 工具与受限解码
    tools = gen_config_dict.get("tools") or []
    tool_decls = []
    for tg in tools:
        if isinstance(tg, dict):
            f_decls = tg.get("function_declarations") or tg.get("functionDeclarations") or []
            tool_decls.extend(f_decls)
        elif hasattr(tg, "function_declarations"):
            tool_decls.extend(getattr(tg, "function_declarations") or [])

    tc = gen_config_dict.get("tool_config") or gen_config_dict.get("toolConfig")
    tc_desc = ""
    if tc:
        fc_cfg = tc.get("function_calling_config") or tc.get("functionCallingConfig") or {}
        mode = fc_cfg.get("mode")
        allowed = fc_cfg.get("allowed_function_names") or fc_cfg.get("allowedFunctionNames")
        tc_desc = f"mode={mode}" + (f", allowed={allowed}" if allowed else "")

    if tool_decls or tc_desc:
        lines.append(f"  🛠️ 工具状态: 注入 {len(tool_decls)} 个工具" + (f" | 🔒 受限解码: {tc_desc}" if tc_desc else ""))
        for d in tool_decls:
            name = d.get("name") if isinstance(d, dict) else getattr(d, "name", "")
            params = (
                (d.get("parameters") or d.get("parameters_json_schema") or {})
                if isinstance(d, dict)
                else (getattr(d, "parameters", None) or getattr(d, "parameters_json_schema", None) or {})
            )
            props = params.get("properties") if isinstance(params, dict) else {}
            if isinstance(props, list):
                prop_keys = [item.get("key") for item in props if isinstance(item, dict) and item.get("key")]
            elif isinstance(props, dict):
                prop_keys = list(props.keys())
            else:
                prop_keys = []

            p_summary = f"params=[{', '.join(prop_keys)}]"
            lines.append(f"    ▸ [函数声明] {name} | {p_summary}")

    # 3. 预填充与末尾断点分析
    if prefill_text:
        lines.append(f"  🩹 预填充 prefill: 共 {len(prefill_text)} 字 | 断点尾部=\"{_format_preview(prefill_text, 100)}\"")

    # 4. 消息末尾切片预览
    if messages:
        first = messages[0]
        f_role = getattr(first, "role", "") if hasattr(first, "role") else (first.get("role") if isinstance(first, dict) else "")
        if f_role in ("system", "developer"):
            f_content = _plain_text_preview(getattr(first, "content", "") if hasattr(first, "content") else first.get("content"))
            lines.append(f"  📜 [第 1 轮 {f_role}]: \"{_format_preview(f_content, 120)}\"")

        last = messages[-1]
        l_role = getattr(last, "role", "unknown") if hasattr(last, "role") else (last.get("role", "unknown") if isinstance(last, dict) else "unknown")
        l_content = _plain_text_preview(getattr(last, "content", "") if hasattr(last, "content") else last.get("content", ""))
        lines.append(f"  📨 [末尾出站轮次 #{num_msgs} {l_role} | {len(l_content)} 字]: \"{_format_preview(l_content, 160)}\"")

    print("\n".join(lines))



def wants_usage(request_obj: Any) -> bool:
    opts = getattr(request_obj, "stream_options", None)
    if opts is None and getattr(request_obj, "model_extra", None):
        opts = request_obj.model_extra.get("stream_options")
    if isinstance(opts, dict):
        return bool(opts.get("include_usage"))
    return False


def make_usage_chunk(response_id: str, model: str, usage: dict, created: Optional[int] = None) -> str:
    chunk = {"id": response_id, "object": "chat.completion.chunk",
             "created": int(created if created is not None else time.time()),
             "model": model, "choices": [], "usage": usage}
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


def is_gemini_response_valid(
    response: Any,
    synthetic_tool_name: str = "",
    prefill_text: str = "",
) -> bool:
    if response is None:
        return False
    if hasattr(response, "candidates") and response.candidates:
        saw_synthetic_call = False
        has_valid_real_part = False
        for cand in response.candidates:
            if hasattr(cand, "content") and hasattr(cand.content, "parts") and cand.content.parts:
                for part in cand.content.parts:
                    fc = getattr(part, "function_call", None)
                    if fc is not None:
                        if synthetic_tool_name and getattr(fc, "name", "") == synthetic_tool_name:
                            saw_synthetic_call = True
                            extracted = extract_synthetic_content(
                                getattr(fc, "args", None),
                                emit_tool_name=synthetic_tool_name,
                                prefill_text=prefill_text,
                            )
                            if extracted.strip() or (prefill_text and extracted):
                                return True
                            continue
                        return True
                    if getattr(part, "inline_data", None) is not None or getattr(part, "file_data", None) is not None:
                        return True
                    if hasattr(part, "text") and isinstance(getattr(part, "text", None), str) and getattr(part, "text", "").strip():
                        if getattr(part, "thought", None) is True:
                            continue
                        has_valid_real_part = True
            elif not synthetic_tool_name and hasattr(cand, "text") and isinstance(cand.text, str) and cand.text.strip():
                has_valid_real_part = True
        if saw_synthetic_call:
            # 命中了合成工具但提取正文为空且无真实工具调用：判定为无效以触发自动重试，防止多嘴普通文本被覆盖为空白回复
            return False
        if has_valid_real_part:
            return True
        return False
    if hasattr(response, "text") and isinstance(response.text, str) and response.text.strip():
        return True
    return False


def _format_assembled_tool_call(
    call_dict: Dict[str, Any],
    tc_index: int,
    indexer: Optional["ToolCallIndexer"] = None,
    candidate_index: int = 0,
) -> Dict[str, Any]:
    """将聚合后的 function_call 转为 OpenAI tool_calls 增量对象，并同步签名与部分顺序。"""
    from message_processing import build_tool_call_id, thought_signature_extra
    from signature_store import SignatureState

    fake_fc = types.FunctionCall(
        id=call_dict.get("id"),
        name=call_dict.get("name") or "unknown",
        args=call_dict.get("args") or {},
    )
    fake_part = types.Part(
        function_call=fake_fc,
        thought_signature=call_dict.get("thought_signature"),
    )
    tc: Dict[str, Any] = {
        "index": tc_index,
        "id": build_tool_call_id(
            fake_fc, fake_part,
            missing_state=(SignatureState.UNSIGNED_FOLLOWER
                           if tc_index > 0 else SignatureState.NO_THOUGHT)),
        "type": "function",
        "function": {
            "name": fake_fc.name,
            "arguments": json.dumps(fake_fc.args, ensure_ascii=False) if fake_fc.args is not None else "{}",
        },
    }
    if indexer and tc_index == 0:
        indexer._first_tool_ids[candidate_index] = tc["id"]
    extra = thought_signature_extra(call_dict.get("thought_signature"))
    if extra:
        tc["extra_content"] = extra
    if indexer:
        indexer.record_tool_call(candidate_index, tc_index)
    return tc


class ToolCallIndexer:
    """一次流式响应内，为 tool_calls 分配稳定递增的 index，聚合分片函数参数，并实时拆包合成传输工具。"""

    def __init__(self, synthetic_tool_name: str = "", prefill_text: str = ""):
        self.synthetic_tool_name: str = (synthetic_tool_name or "").strip()
        self.prefill_text: str = prefill_text or ""
        self._next: Dict[int, int] = {}
        self._seen_tool_calls: set[int] = set()
        self._ordinary_parts: Dict[int, list] = {}
        self._part_order: Dict[int, list] = {}
        self._assemblers: Dict[int, Any] = {}
        self._pending_images: Dict[int, list[bytes]] = {}
        self._first_tool_ids: Dict[int, str] = {}
        self._extra_emitted: set[int] = set()

    def record_image_bytes(self, candidate_index: int, img_bytes: bytes) -> None:
        if img_bytes:
            self._pending_images.setdefault(candidate_index, []).append(img_bytes)

    def note_candidate_signature(self, candidate_index: int, sig: Optional[bytes]) -> None:
        if not sig:
            return
        self._assembler(candidate_index).note_turn_signature(sig)
        # 若首个工具调用已提前发出但当时尚未拿到尾随签名，立即补绑到缓存中
        first_id = self._first_tool_ids.get(candidate_index)
        if first_id:
            from signature_store import signature_store, SignatureRecord, SignatureState
            rec = signature_store.get_record(first_id)
            if rec is None or rec.state is not SignatureState.SIGNED:
                signature_store.put_record(
                    first_id,
                    SignatureRecord(
                        SignatureState.SIGNED,
                        sig,
                        upstream_id=bool(rec and rec.upstream_id),
                    ),
                )

    def bind_trailing_image_signature(self, candidate_index: int, sig: Optional[bytes]) -> None:
        if not sig:
            return
        self.note_candidate_signature(candidate_index, sig)
        imgs = self._pending_images.get(candidate_index)
        if imgs:
            from signature_store import image_signature_store
            for ib in imgs:
                if not image_signature_store.get(ib):
                    image_signature_store.put(ib, sig)

    def _assembler(self, candidate_index: int = 0):
        from message_processing import FunctionCallStreamAssembler
        asm = self._assemblers.get(candidate_index)
        if asm is None:
            asm = FunctionCallStreamAssembler(
                synthetic_tool_name=self.synthetic_tool_name,
                prefill_text=self.prefill_text,
            )
            self._assemblers[candidate_index] = asm
        return asm

    def feed_function_call(self, candidate_index: int, fc: Any, sig: Optional[bytes]) -> List[Dict[str, Any]]:
        return self._assembler(candidate_index).feed(fc, thought_signature=sig)

    def feed_function_call_ex(
        self, candidate_index: int, fc: Any, sig: Optional[bytes]
    ) -> tuple[List[Dict[str, Any]], str, Optional[bytes]]:
        return self._assembler(candidate_index).feed_with_synthetic(fc, thought_signature=sig)

    def has_synthetic_hit(self, candidate_index: int = 0) -> bool:
        asm = self._assemblers.get(candidate_index)
        return bool(asm and asm.synthetic_hit)

    def has_synthetic_halted(self, candidate_index: int = 0) -> bool:
        asm = self._assemblers.get(candidate_index)
        return bool(asm and asm.synthetic_halted)

    def synthetic_halt_reason(self, candidate_index: int = 0) -> str:
        asm = self._assemblers.get(candidate_index)
        return (asm.synthetic_halt_reason if asm else "") or ""

    def has_unclosed_synthetic(self, candidate_index: int = 0) -> bool:
        asm = self._assemblers.get(candidate_index)
        return bool(asm and asm.has_unclosed_synthetic())

    def flush_synthetic_tail(self, candidate_index: int = 0) -> str:
        asm = self._assemblers.get(candidate_index)
        return asm.flush_synthetic_tail() if asm else ""

    def pop_synth_signature(self, candidate_index: int = 0) -> Optional[bytes]:
        asm = self._assemblers.get(candidate_index)
        return asm.pop_synth_signature() if asm else None

    def flush_function_calls(self, candidate_index: int = 0) -> List[Dict[str, Any]]:
        asm = self._assemblers.get(candidate_index)
        return asm.flush() if asm else []

    def has_pending_function_call(self, candidate_index: int = 0) -> bool:
        asm = self._assemblers.get(candidate_index)
        return bool(asm and asm.has_pending())

    def has_received_synthetic_text(self, candidate_index: int = 0) -> bool:
        asm = self._assemblers.get(candidate_index)
        return bool(asm and asm.has_received_synthetic_text())

    def next_index(self, candidate_index: int = 0) -> int:
        i = self._next.get(candidate_index, 0)
        self._next[candidate_index] = i + 1
        self._seen_tool_calls.add(candidate_index)
        return i

    def record_tool_call(self, candidate_index: int, tool_index: int) -> None:
        self._part_order.setdefault(candidate_index, []).append(
            {"type": "tool_call", "index": tool_index})

    def record_ordinary_part(self, candidate_index: int, metadata: dict) -> int:
        items = self._ordinary_parts.setdefault(candidate_index, [])
        orders = self._part_order.setdefault(candidate_index, [])
        kind = metadata.get("kind")
        # 合并相邻的同类型（text / thought）普通增量块，避免上千个碎字典撑大收尾拓扑与下一轮历史解析开销
        if (
            items
            and orders
            and orders[-1].get("type") == "ordinary"
            and orders[-1].get("index") == len(items) - 1
            and kind in ("text", "thought")
            and items[-1].get("kind") == kind
            and not items[-1].get("thought_signature")
        ):
            prev = items[-1]
            add_txt = metadata.get("text") or ""
            if add_txt:
                prev["text"] = (prev.get("text") or "") + add_txt
            if metadata.get("thought_signature") and not prev.get("thought_signature"):
                prev["thought_signature"] = metadata["thought_signature"]
            return len(items) - 1

        index = len(items)
        items.append(dict(metadata))
        orders.append({"type": "ordinary", "index": index})
        return index

    def build_google_extra(self, candidate_index: int = 0) -> Dict[str, Any]:
        """构建精简后的单次收尾/工具拓扑元数据（仅在收尾帧或工具调用帧发送唯一一次）。"""
        metadata_to_emit, order_to_emit = self.topology(candidate_index)
        google_extra: Dict[str, Any] = {}
        for item in reversed(metadata_to_emit):
            if item.get("thought_signature"):
                google_extra["thought_signature"] = item["thought_signature"]
                google_extra["thought_signature_part"] = item.get("kind")
                break
        if metadata_to_emit:
            google_extra["ordinary_parts"] = metadata_to_emit
        if self.has_tool_calls(candidate_index) and order_to_emit:
            google_extra["part_order"] = order_to_emit
        return google_extra

    def mark_extra_emitted(self, candidate_index: int = 0) -> None:
        self._extra_emitted.add(candidate_index)

    def has_emitted_extra(self, candidate_index: int = 0) -> bool:
        return candidate_index in self._extra_emitted

    def topology(self, candidate_index: int = 0) -> tuple[list, list]:
        return (
            list(self._ordinary_parts.get(candidate_index, [])),
            list(self._part_order.get(candidate_index, [])),
        )

    def has_tool_calls(self, candidate_index: int = 0) -> bool:
        return candidate_index in self._seen_tool_calls


def convert_chunk_to_openai(chunk: Any, model_name: str, response_id: str, candidate_index: int = 0,
                            indexer: Optional[ToolCallIndexer] = None) -> str:
    from message_processing import (
        parse_gemini_response_for_reasoning_and_content,
        thought_signature_extra,
        ordinary_part_metadata,
        _convert_image_to_markdown,
        _signature_bytes,
    )
    delta_payload = {}
    openai_finish_reason = None

    if hasattr(chunk, "candidates") and chunk.candidates and len(chunk.candidates) > candidate_index:
        candidate = chunk.candidates[candidate_index]
        raw_gemini_finish_reason = getattr(candidate, "finish_reason", None)
        if raw_gemini_finish_reason:
            if hasattr(raw_gemini_finish_reason, "name"):
                raw_gemini_finish_reason_str = raw_gemini_finish_reason.name.upper()
            else:
                raw_gemini_finish_reason_str = str(raw_gemini_finish_reason).upper()

            if raw_gemini_finish_reason_str == "CONTINUATION":
                # 分段续写（Long Decode）中间段标记，不可提前结束下游流或冲刷工具聚合器
                openai_finish_reason = None
            elif raw_gemini_finish_reason_str == "STOP":
                openai_finish_reason = "stop"
            elif raw_gemini_finish_reason_str in (
                "MAX_TOKENS",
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

        tool_call_deltas = []
        ordinary_metadata = []
        part_order = []
        ordinary_signature = None
        ordinary_signature_kind = None
        synthetic_text_deltas: List[str] = []

        def _emit_assembled_call(call_dict: Dict[str, Any]) -> None:
            tc_index = indexer.next_index(candidate_index) if indexer else len(tool_call_deltas)
            tc = _format_assembled_tool_call(call_dict, tc_index, indexer=indexer, candidate_index=candidate_index)
            part_order.append({"type": "tool_call", "index": tc_index})
            tool_call_deltas.append(tc)

        if hasattr(candidate, "content") and hasattr(candidate.content, "parts") and candidate.content.parts:
            for part in candidate.content.parts:
                fc = getattr(part, "function_call", None)
                sig = _signature_bytes(part, fc)
                if fc is None:
                    is_thought = getattr(part, "thought", None) is True
                    if (indexer and indexer.has_synthetic_hit(candidate_index)
                            and not is_thought
                            and getattr(part, "inline_data", None) is None
                            and getattr(part, "file_data", None) is None):
                        if sig:
                            indexer.note_candidate_signature(candidate_index, sig)
                            ordinary_signature = sig
                            ordinary_signature_kind = "text"
                        continue
                    text_value = getattr(part, "text", None)
                    if text_value is None and getattr(part, "inline_data", None) is not None:
                        inline = part.inline_data
                        if indexer and getattr(inline, "data", None):
                            indexer.record_image_bytes(candidate_index, inline.data)
                        text_value = _convert_image_to_markdown(inline.data, inline.mime_type)
                    elif text_value is None and getattr(part, "file_data", None) is not None:
                        text_value = f"![Image]({part.file_data.file_uri})"
                    text_value = "" if text_value is None else str(text_value)
                    if is_thought:
                        kind = "thought"
                    elif text_value == "" and sig:
                        kind = "signature_only"
                    else:
                        kind = "text"
                    metadata = ordinary_part_metadata(kind, text_value, sig)
                    if indexer:
                        ordinary_index = indexer.record_ordinary_part(candidate_index, metadata)
                    else:
                        ordinary_index = len(ordinary_metadata)
                    part_order.append({"type": "ordinary", "index": ordinary_index})
                    ordinary_metadata.append(metadata)
                    if sig:
                        if indexer:
                            indexer.bind_trailing_image_signature(candidate_index, sig)
                        ordinary_signature = sig
                        ordinary_signature_kind = kind
                    continue

                if indexer is not None:
                    completed_calls, synth_delta, synth_sig = indexer.feed_function_call_ex(candidate_index, fc, sig)
                    for c_item in completed_calls:
                        _emit_assembled_call(c_item)
                    if synth_delta or synth_sig:
                        if synth_delta:
                            synthetic_text_deltas.append(synth_delta)
                        metadata = ordinary_part_metadata("text", synth_delta, synth_sig)
                        ordinary_index = indexer.record_ordinary_part(candidate_index, metadata)
                        part_order.append({"type": "ordinary", "index": ordinary_index})
                        ordinary_metadata.append(metadata)
                        if synth_sig:
                            ordinary_signature = synth_sig
                            ordinary_signature_kind = "text"
                else:
                    _emit_assembled_call({
                        "id": getattr(fc, "id", None),
                        "name": getattr(fc, "name", "unknown"),
                        "args": getattr(fc, "args", None) or {},
                        "thought_signature": sig,
                    })

        if openai_finish_reason and indexer is not None and indexer.has_pending_function_call(candidate_index):
            for c_item in indexer.flush_function_calls(candidate_index):
                _emit_assembled_call(c_item)

        if indexer is not None and (openai_finish_reason or indexer.has_synthetic_halted(candidate_index)):
            tail_synth = indexer.flush_synthetic_tail(candidate_index)
            tail_sig = indexer.pop_synth_signature(candidate_index)
            if tail_synth or tail_sig:
                if tail_synth:
                    synthetic_text_deltas.append(tail_synth)
                metadata = ordinary_part_metadata("text", tail_synth, tail_sig)
                ordinary_index = indexer.record_ordinary_part(candidate_index, metadata)
                part_order.append({"type": "ordinary", "index": ordinary_index})
                ordinary_metadata.append(metadata)
                if tail_sig:
                    ordinary_signature = tail_sig
                    ordinary_signature_kind = "text"
            if indexer.has_synthetic_halted(candidate_index) and not indexer.has_tool_calls(candidate_index):
                openai_finish_reason = "stop"

        if indexer and indexer.has_synthetic_hit(candidate_index) and not indexer.has_tool_calls(candidate_index):
            if openai_finish_reason == "tool_calls":
                openai_finish_reason = "stop"
        elif (openai_finish_reason == "stop" and indexer
                and indexer.has_tool_calls(candidate_index)):
            openai_finish_reason = "tool_calls"

        if tool_call_deltas:
            delta_payload["tool_calls"] = tool_call_deltas

        reasoning_text, normal_text = parse_gemini_response_for_reasoning_and_content(candidate)
        if indexer and indexer.has_synthetic_hit(candidate_index):
            normal_text = "".join(synthetic_text_deltas)

        if (openai_finish_reason and _safety_score_enabled()
                and hasattr(candidate, "safety_ratings") and candidate.safety_ratings):
            normal_text += _create_safety_ratings_html(candidate.safety_ratings)

        if reasoning_text:
            delta_payload["reasoning_content"] = reasoning_text
        if normal_text:
            delta_payload["content"] = normal_text
        elif tool_call_deltas:
            delta_payload["content"] = None
        elif not reasoning_text and openai_finish_reason is None:
            delta_payload["content"] = ""

        # 仅在收尾帧 (openai_finish_reason is not None) 或携带真实工具调用帧发送唯一一次拓扑扩展，
        # 彻底杜绝普通流式 token 帧每帧重复背负累积全文导致的 O(N^2) 响应体膨胀与酒馆越写越卡！
        should_emit_extra = bool(openai_finish_reason is not None or tool_call_deltas)
        if should_emit_extra:
            if indexer is not None:
                google_extra = indexer.build_google_extra(candidate_index)
                if not google_extra.get("thought_signature") and ordinary_signature:
                    google_extra.update((thought_signature_extra(
                        ordinary_signature, ordinary_signature_kind) or {}).get("google", {}))
                if google_extra:
                    delta_payload["extra_content"] = {"google": google_extra}
                    if openai_finish_reason is not None:
                        indexer.mark_extra_emitted(candidate_index)
            else:
                google_extra = {}
                for item in reversed(ordinary_metadata):
                    if item.get("thought_signature"):
                        google_extra["thought_signature"] = item["thought_signature"]
                        google_extra["thought_signature_part"] = item.get("kind")
                        break
                if not google_extra.get("thought_signature") and ordinary_signature:
                    google_extra.update((thought_signature_extra(
                        ordinary_signature, ordinary_signature_kind) or {}).get("google", {}))
                if ordinary_metadata:
                    google_extra["ordinary_parts"] = ordinary_metadata
                if tool_call_deltas and part_order:
                    google_extra["part_order"] = part_order
                if google_extra:
                    delta_payload["extra_content"] = {"google": google_extra}

    if not delta_payload and openai_finish_reason is None:
        delta_payload["content"] = ""

    chunk_data = {
        "id": response_id, "object": "chat.completion.chunk", "created": int(time.time()), "model": model_name,
        "choices": [{"index": candidate_index, "delta": delta_payload, "finish_reason": openai_finish_reason}]
    }
    return f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"


async def _chunk_openai_response_dict_for_sse(
    openai_response_dict: Dict[str, Any],
    response_id_override: Optional[str] = None,
    model_name_override: Optional[str] = None,
    include_usage: bool = False,
):
    resp_id = response_id_override or openai_response_dict.get("id", f"chatcmpl-fakestream-{int(time.time())}")
    model_name = model_name_override or openai_response_dict.get("model", "unknown")
    created_time = openai_response_dict.get("created", int(time.time()))

    choices = openai_response_dict.get("choices", [])
    if not choices:
        yield f"data: {json.dumps({'id': resp_id, 'object': 'chat.completion.chunk', 'created': created_time, 'model': model_name, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'error'}]})}\n\n"
        yield "data: [DONE]\n\n"
        return

    for choice_idx, choice in enumerate(choices):
        message = choice.get("message", {})
        final_finish_reason = choice.get("finish_reason", "stop")

        def _sse(delta):
            payload = {"id": resp_id, "object": "chat.completion.chunk", "created": created_time,
                       "model": model_name, "choices": [{"index": choice_idx, "delta": delta,
                                                         "finish_reason": None}]}
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        reasoning_content = message.get("reasoning_content", "")
        actual_content = message.get("content")
        if reasoning_content:
            yield _sse({"reasoning_content": reasoning_content})
            await asyncio.sleep(0.01)

        if actual_content is not None:
            content_to_chunk = actual_content
            if "![Image](data:image/" in content_to_chunk or "![Generated Image](data:" in content_to_chunk:
                chunk_size = max(1, len(content_to_chunk))
            else:
                chunk_size = max(1, math.ceil(len(content_to_chunk) / 10)) if content_to_chunk else 1
            if not content_to_chunk and not reasoning_content:
                yield _sse({"content": ""})
            else:
                for i in range(0, len(content_to_chunk), chunk_size):
                    yield _sse({"content": content_to_chunk[i:i + chunk_size]})
                    if len(content_to_chunk) > chunk_size:
                        await asyncio.sleep(0.01)

        for tc_item_idx, tool_call_item in enumerate(message.get("tool_calls") or []):
            tool_delta = {
                "index": tc_item_idx,
                "id": tool_call_item["id"],
                "type": "function",
                "function": {"name": tool_call_item["function"]["name"], "arguments": ""},
            }
            if tool_call_item.get("extra_content") is not None:
                tool_delta["extra_content"] = tool_call_item["extra_content"]
            yield _sse({"tool_calls": [tool_delta]})
            await asyncio.sleep(0.01)
            yield _sse({"tool_calls": [{
                "index": tc_item_idx,
                "id": tool_call_item["id"],
                "function": {"arguments": tool_call_item["function"]["arguments"]},
            }]})
            await asyncio.sleep(0.01)

        fin_delta: Dict[str, Any] = {}
        if message.get("extra_content") is not None:
            fin_delta["extra_content"] = message["extra_content"]
        yield f"data: {json.dumps({'id': resp_id, 'object': 'chat.completion.chunk', 'created': created_time, 'model': model_name, 'choices': [{'index': choice_idx, 'delta': fin_delta, 'finish_reason': final_finish_reason}]}, ensure_ascii=False)}\n\n"

    if include_usage:
        usage = openai_response_dict.get("usage")
        if isinstance(usage, dict):
            yield make_usage_chunk(resp_id, model_name, usage, created=created_time)

    yield "data: [DONE]\n\n"


def _prepend_prefill(openai_dict: Dict[str, Any], prefill_text: str) -> Dict[str, Any]:
    if not prefill_text:
        return openai_dict
    try:
        for choice in (openai_dict.get("choices") or []):
            msg = choice.get("message")
            if not isinstance(msg, dict) or msg.get("tool_calls"):
                continue
            existing = msg.get("content") or ""
            msg["content"] = prefill_text + strip_prefill_overlap(prefill_text, existing)
    except Exception:
        pass
    return openai_dict


def _dedup_sse_chunk_content(sse_line: str, deduper: PrefillDeduper, force_flush: bool = False) -> Optional[str]:
    if deduper.done and not force_flush:
        return sse_line
    try:
        payload = json.loads(sse_line[len("data: "):].strip())
        choices = payload.get("choices") or []
        if not choices:
            return sse_line
        choice = choices[0]
        delta = choice.get("delta") or {}
        content = delta.get("content")
        has_finish = bool(choice.get("finish_reason"))

        out = deduper.feed(content) if content else ""
        if has_finish or force_flush:
            out += deduper.flush()

        if out:
            delta["content"] = out
            choice["delta"] = delta
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        if content is not None:
            delta.pop("content", None)
        if delta or has_finish:
            choice["delta"] = delta
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        return None
    except Exception:
        return sse_line


def _strip_sse_reasoning_chunk(sse_line: str) -> Optional[str]:
    """在流内无感剥壳回退重连时，过滤重连流中重复生成的 reasoning_content 块。"""
    if '"reasoning_content":' not in sse_line:
        return sse_line
    try:
        payload = json.loads(sse_line[len("data: "):].strip())
        choices = payload.get("choices") or []
        if not choices:
            return sse_line
        choice = choices[0]
        delta = choice.get("delta") or {}
        delta.pop("reasoning_content", None)
        has_finish = choice.get("finish_reason") is not None
        has_meaningful = bool(
            delta.get("content")
            or delta.get("tool_calls")
            or delta.get("extra_content")
            or delta.get("role")
        )
        if has_meaningful or has_finish:
            choice["delta"] = delta
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        return None
    except Exception:
        return sse_line


def _extract_sse_body_char_count(sse_chunk: str) -> int:
    """从单帧 OpenAI SSE 字符串提取真实可见正文/工具参数字符数（跳过 base64 图片避免实况速度虚高）。"""
    if not sse_chunk or "data:image/" in sse_chunk:
        return 0
    for line in sse_chunk.splitlines():
        line_s = line.strip()
        if not line_s.startswith("data:"):
            continue
        raw = line_s[5:].strip()
        if not raw or raw == "[DONE]":
            continue
        try:
            obj = json.loads(raw)
            choices = obj.get("choices") or []
            if not choices:
                return 0
            delta = choices[0].get("delta") or {}
            total = 0
            ct = delta.get("content")
            if isinstance(ct, str) and "data:image/" not in ct:
                total += len(ct)
            tcs = delta.get("tool_calls")
            if isinstance(tcs, list):
                for tc in tcs:
                    fn = tc.get("function") if isinstance(tc, dict) else None
                    args_s = fn.get("arguments") if isinstance(fn, dict) else None
                    if isinstance(args_s, str):
                        total += len(args_s)
            return total
        except Exception:
            return 0
    return 0


def _sse_chunk_has_visible_body(sse_line: str) -> bool:
    """判断 SSE 帧是否包含真实的可见正文 (content) 或真实工具调用 (tool_calls)，严格排除纯思考块。"""
    return bool(
        '"tool_calls":' in sse_line
        or ('"content":' in sse_line and '"content": ""' not in sse_line and '"content": null' not in sse_line)
    )
