"""
预填充（prefill）兼容改写、控制台指令注入、思维链未闭合标签守卫与流式/非流式重叠去重模块。

从原 message_processing.py 精准拆离，message_processing.py 保留同名兼容导出以确保所有既有调用方零破坏。
"""

import re
from typing import Any, List, Optional, Tuple

from models import OpenAIMessage
from synthetic_wrapper import (
    LexicalState,
    build_sandbox_control_instruction,
)


def _message_text(content: Any) -> str:
    """从 OpenAIMessage.content（str 或分段 list）里提取纯文本。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, dict) and p.get("type") == "text":
                parts.append(p.get("text", ""))
            elif hasattr(p, "text") and isinstance(getattr(p, "text", None), str):
                parts.append(p.text)
        return "".join(parts)
    return ""


def _is_empty_message(msg: OpenAIMessage) -> bool:
    if getattr(msg, "tool_calls", None):
        return False
    return not _message_text(msg.content).strip()


DEFAULT_PREFILL_INSTRUCTION = (
    "[继续输出] 下面是你这条回复已经写好的开头，请紧接在最后一个字符之后无缝往下续写，"
    "严禁重复已经写出的开头内容或标签，也不要添加任何前言、解释或标注："
)


DEFAULT_KEEP_TURN_NUDGE = (
    "[继续] 请紧接在你上一条回复的断点处无缝往下写，严禁重复已写出的内容或开标签，不要任何前言或解释。"
)


DEFAULT_IMAGE_PREFILL_NUDGE = (
    "[继续] 按上面说的风格与要求，直接输出图片本身，不要输出任何文字描述或字符画。"
)


def select_prefill_template(user_template: str, is_image_model: bool) -> str:
    """选用续写指令：生图模型在用户未自定义时改用默认出图推动语。"""
    tpl = (user_template or "").strip()
    if tpl:
        return tpl
    return DEFAULT_IMAGE_PREFILL_NUDGE if is_image_model else ""


def format_prefill_compat_log(mode: str, prefill_text: str) -> str:
    """按模式说明预填充兼容改写方式（Express / Cookie 双通道共用）。"""
    n = len(prefill_text)
    if mode == "keep_turn":
        return (f"🩹 [预填充兼容] 预填充（{n} 字）保留为 model 轮次，其后补一句续写推动语；"
                "输出会把它拼回开头。")
    if mode == "minimal":
        return ("🩹 [预填充兼容] 仅补占位 user 保证不报错；预填充**不会**拼回输出开头"
                "（预设的思考开标签可能因此缺失，酒馆正则会抓不到）。")
    return (f"🩹 [预填充兼容] 预填充（{n} 字）已并入末尾 user 消息作为续写指令，并将拼回输出开头。"
            "若预填充停在半截词/半截标签且模型接不上，可试试「保留模型轮次」。")


def apply_console_injection(
    messages: List[OpenAIMessage],
    system_text: str = "",
    prefill_text: str = "",
    has_tools: bool = False,
    is_image_model: bool = False,
    allow_image_prefill: bool = False,
) -> Tuple[List[OpenAIMessage], List[str]]:
    """把控制台配置的 system 指令 / 预填充注入到消息里。"""
    notes: List[str] = []
    system_text = (system_text or "").strip()
    prefill_text = (prefill_text or "").strip()
    if not system_text and not prefill_text:
        return messages, notes

    new_msgs = list(messages or [])

    if system_text:
        insert_at = 0
        for i, m in enumerate(new_msgs):
            if m.role in ("system", "developer"):
                insert_at = i + 1
        new_msgs.insert(insert_at, OpenAIMessage(role="system", content=system_text))
        notes.append(f"💉 [控制台注入] 已追加 system 指令（{len(system_text)} 字）。")

    if prefill_text:
        if has_tools:
            notes.append("💉 [控制台注入] 请求带函数调用，已跳过预填充注入（避免打乱工具往返）。")
        elif is_image_model and not allow_image_prefill:
            notes.append("💉 [控制台注入] 生图模型，已跳过预填充注入"
                         "（如需用预填充引导画风，请在控制台打开「生图也注入预填充」）。")
        else:
            idx = len(new_msgs) - 1
            while idx >= 0 and _is_empty_message(new_msgs[idx]):
                idx -= 1
            client_has_prefill = (idx >= 0 and new_msgs[idx].role == "assistant"
                                  and not getattr(new_msgs[idx], "tool_calls", None))
            if client_has_prefill:
                notes.append("💉 [控制台注入] 客户端已自带预填充，跳过注入（不覆盖前端预设）。")
            else:
                new_msgs = new_msgs[:idx + 1]
                new_msgs.append(OpenAIMessage(role="assistant", content=prefill_text))
                notes.append(f"💉 [控制台注入] 已注入预填充（{len(prefill_text)} 字），"
                             "下面按预填充兼容模式处理。")

    return new_msgs, notes


_VOID_HTML_TAGS = {
    "br", "hr", "img", "input", "meta", "link", "area", "base",
    "col", "embed", "param", "source", "track", "wbr",
}

_ANY_TAG_TOKEN_RE = re.compile(
    r"<\s*(/)?\s*([A-Za-z\u4e00-\u9fff\u3040-\u30ff][A-Za-z0-9_\-~.:\u4e00-\u9fff\u3040-\u30ff]{0,48})"
    r"(?:\s+[^<>]*?)?\s*(/)?\s*>"
)

_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?(?:-->|\Z)")

_COT_EXACT_NAMES = {
    "think", "thinking", "thought", "thoughts", "cot",
    "reasoning", "reason", "reflection", "reflect",
    "analysis", "analyze", "analyse", "plan", "planning",
    "scratchpad", "monologue", "brainstorm", "brainstorming",
    "draft", "ponder", "deliberate", "meditate", "introspection", "logic",
}

_COT_SUBSTR_HINTS = (
    "think", "thought", "cot", "reason", "reflect", "scratchpad", "monologue",
    "思考", "思维", "推理", "推演", "构思", "分析", "独白", "心声", "心理", "草稿", "审视", "规划",
)

_NON_COT_BODY_OR_LAYOUT_HINTS = (
    "content", "output", "response", "reply", "answer", "story", "narrative",
    "body", "card", "box", "panel", "status", "style", "script", "widget", "container",
    "正文", "回复", "美化", "状态", "面板", "界面",
)

_STANDARD_HTML_LAYOUT_TAGS = {
    "html", "head", "body", "div", "span", "p", "a", "b", "i", "u", "s",
    "strong", "em", "small", "mark", "del", "ins", "sub", "sup",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li", "dl", "dt", "dd",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption", "colgroup",
    "details", "summary", "dialog", "section", "article", "aside", "nav", "header", "footer", "main",
    "figure", "figcaption", "blockquote", "pre", "code", "kbd", "samp", "var",
    "style", "script", "svg", "path", "g", "circle", "rect", "line", "polygon", "canvas",
    "form", "label", "button", "select", "option", "textarea", "fieldset", "legend",
    "font", "center", "marquee", "ruby", "rt", "rp", "iframe", "audio", "video",
}


def _mask_code_and_comments(text: str) -> str:
    """将围栏代码块、行内反引号代码与 HTML 注释等长替换为空格，防止代码中的 `<` `>` 干扰标签栈识别。"""
    if not text:
        return ""
    lex = LexicalState()
    metas, _ = lex.scan(text)
    chars = [" " if metas[i].in_code and ch != "\n" else ch for i, ch in enumerate(text)]
    masked = "".join(chars)
    if "<!--" in masked:
        masked = _HTML_COMMENT_RE.sub(lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)), masked)
    return masked


def _scan_unclosed_tag_stack(text: str) -> List[str]:
    """扫描文本（跳过代码块与注释）并返回所有开启但尚未闭合的标签栈（保留原始大小写）。"""
    if not text or "<" not in text:
        return []
    masked = _mask_code_and_comments(text)
    stack: List[str] = []
    for m in _ANY_TAG_TOKEN_RE.finditer(masked):
        is_close = bool(m.group(1))
        name = m.group(2)
        is_self_close = bool(m.group(3)) or m.group(0).rstrip().endswith("/>")
        low_name = name.lower()
        if low_name in _VOID_HTML_TAGS or low_name.startswith(("http:", "https:", "mailto:", "ftp:")):
            continue
        if is_close:
            for idx in range(len(stack) - 1, -1, -1):
                if stack[idx].lower() == low_name:
                    stack.pop(idx)
                    break
        elif not is_self_close:
            stack.append(name)
    return stack


def _is_cot_semantic_tag(tag_name: str) -> bool:
    """判定标签名是否属于思维链/推理类语义标签（排除 HTML 前端美化标签与正文容器标签）。"""
    if not tag_name:
        return False
    low = tag_name.strip().lower()
    # 兼容命名空间前缀（如 antml:thinking -> thinking）
    if ":" in low:
        low = low.rsplit(":", 1)[-1]
    norm = low.strip("_-~.")
    if not norm or norm in _STANDARD_HTML_LAYOUT_TAGS:
        return False
    if norm in _COT_EXACT_NAMES:
        return True
    if any(bad in norm for bad in _NON_COT_BODY_OR_LAYOUT_HINTS):
        return False
    return any(hint in norm for hint in _COT_SUBSTR_HINTS)


def detect_unclosed_tag(text: str) -> Optional[str]:
    """找出文本里（忽略代码块与注释后）"开了但没闭合"的最后一个标签名，用于输出侧防双开标签去重。"""
    stack = _scan_unclosed_tag_stack(text)
    return stack[-1] if stack else None


def detect_unclosed_cot_tag(text: str) -> Optional[str]:
    """找出预填充末尾真正处于未闭合状态的思维链标签名；若停在前端美化 HTML 或正文标签内则返回 None。"""
    stack = _scan_unclosed_tag_stack(text)
    if not stack:
        return None
    for idx in range(len(stack) - 1, -1, -1):
        cand = stack[idx]
        low = cand.lower()
        if any(b in low for b in ("content", "output", "response", "reply", "answer", "正文", "回复")):
            return None
        if _is_cot_semantic_tag(cand):
            return cand
    return None


def build_cot_guard(tag: str, is_keep_turn: bool = False) -> str:
    """生成"必须先写完思维链再写正文"的硬性格式要求（思维链守卫）。"""
    pos_ref = "上一条回复已写好的开头" if is_keep_turn else "下方已写好的开头"
    return (
        f"（格式硬性要求：{pos_ref}正停在未闭合的 <{tag}> 标签内部；"
        f"请直接从断点处继续写出 <{tag}> 内的完整思考内容，写完后用 </{tag}> 闭合，然后才开始写正文；"
        f"不要再次重复输出 <{tag}> 开标签，不要跳过思考直接写正文，也不允许只写一个空标签。）"
    )


def _append_control_to_last_user(messages: List[OpenAIMessage], control_text: str) -> List[OpenAIMessage]:
    """当请求无 prefill 时，将合成工具传输指令追加到最后一条 user 消息末尾（若仅含 system 消息则补一条 user）。"""
    if not control_text or not messages:
        return messages
    new_msgs = list(messages)
    sep = "\n\n"
    for i in range(len(new_msgs) - 1, -1, -1):
        if new_msgs[i].role == "user":
            prev_u = new_msgs[i]
            if isinstance(prev_u.content, str):
                new_msgs[i] = prev_u.model_copy(update={"content": prev_u.content + sep + control_text.strip()})
            elif isinstance(prev_u.content, list):
                merged_list = list(prev_u.content) + [{"type": "text", "text": sep + control_text.strip()}]
                new_msgs[i] = prev_u.model_copy(update={"content": merged_list})
            return new_msgs
    new_msgs.append(OpenAIMessage(role="user", content=control_text.strip()))
    return new_msgs


def apply_prefill_compat(
    messages: List[OpenAIMessage],
    mode: str = "smart",
    allow_model_last: bool = False,
    instruction_template: str = "",
    cot_guard: bool = True,
    synthetic_tool_name: str = "",
    has_callable_client_tools: bool = False,
) -> Tuple[List[OpenAIMessage], str, bool]:
    """
    预填充(prefill)兼容：Gemini 3.x / 4.x 拒绝以 assistant/model 结尾的请求（400）。
    自动穿透末尾或中间夹杂的 system 消息识别真实的最后一条对话轮次，并保留全部 system 消息。
    返回 (处理后的消息列表, 需拼回输出开头的预填充文本, 是否检测到预填充)。
    """
    if not messages:
        return messages, "", False

    if mode == "off":
        if synthetic_tool_name:
            ctrl = build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=False,
                has_callable_client_tools=has_callable_client_tools,
            )
            return _append_control_to_last_user(messages, ctrl), "", False
        return messages, "", False

    # 倒序寻找最后一条非空且非 system/developer 的实际对话消息（因为它们会被抽入 system_instruction，不进入 contents）
    idx = len(messages) - 1
    while idx >= 0 and (_is_empty_message(messages[idx]) or messages[idx].role in ("system", "developer")):
        idx -= 1
    if idx < 0:
        if synthetic_tool_name:
            ctrl = build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=False,
                has_callable_client_tools=has_callable_client_tools,
            )
            return _append_control_to_last_user(messages, ctrl), "", False
        return messages, "", False

    last = messages[idx]
    if last.role != "assistant" or getattr(last, "tool_calls", None):
        if synthetic_tool_name:
            ctrl = build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=False,
                has_callable_client_tools=has_callable_client_tools,
            )
            return _append_control_to_last_user(messages, ctrl), "", False
        return messages, "", False

    # 向上收集末尾所有连续的 assistant 预填充消息（穿透中间夹杂的空消息或 system/developer 消息）
    start_idx = idx
    while start_idx > 0:
        prev_m = messages[start_idx - 1]
        if _is_empty_message(prev_m) or prev_m.role in ("system", "developer"):
            start_idx -= 1
            continue
        if prev_m.role == "assistant" and not getattr(prev_m, "tool_calls", None):
            start_idx -= 1
            continue
        break
    # 将 start_idx 向前收紧到第一条实际的 assistant 预填充处（其前面的 system/developer 留在 prefix_msgs 中）
    while start_idx < idx and (messages[start_idx].role in ("system", "developer") or _is_empty_message(messages[start_idx])):
        start_idx += 1

    prefill_segments: List[str] = []
    trailing_system_msgs: List[OpenAIMessage] = []
    for k in range(start_idx, len(messages)):
        m_item = messages[k]
        if m_item.role in ("system", "developer"):
            if not _is_empty_message(m_item):
                trailing_system_msgs.append(m_item)
        elif not _is_empty_message(m_item) and m_item.role == "assistant":
            seg_text = _message_text(m_item.content)
            if seg_text and seg_text.strip():
                prefill_segments.append(seg_text.lstrip("\r\n").rstrip(" \t\r"))

    raw_prefill = "\n\n".join(prefill_segments)
    if not raw_prefill or not raw_prefill.strip():
        if synthetic_tool_name:
            ctrl = build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=False,
                has_callable_client_tools=has_callable_client_tools,
            )
            return _append_control_to_last_user(messages, ctrl), "", False
        return messages, "", False

    prefill = raw_prefill.lstrip("\r\n").rstrip(" \t\r")
    if prefill.endswith("\n\n"):
        prefill = prefill.rstrip("\n") + "\n"

    prefix_msgs = list(messages[:start_idx])
    merged_assistant_msg = OpenAIMessage(role="assistant", content=prefill)
    merged_assistant_msg._is_prefill_stub = True

    if mode == "minimal":
        new_msgs = prefix_msgs + trailing_system_msgs + [merged_assistant_msg]
        tail_text = "(请继续)"
        if synthetic_tool_name:
            unclosed_min = detect_unclosed_cot_tag(prefill) if cot_guard else None
            tail_text += "\n" + build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=True,
                unclosed_tag=unclosed_min,
                has_callable_client_tools=has_callable_client_tools,
            )
        new_msgs.append(OpenAIMessage(role="user", content=tail_text))
        return new_msgs, "", True

    if allow_model_last and not synthetic_tool_name:
        return prefix_msgs + trailing_system_msgs + [merged_assistant_msg], prefill, True

    unclosed_tag = detect_unclosed_cot_tag(prefill) if cot_guard else None

    if mode == "keep_turn":
        new_msgs = prefix_msgs + trailing_system_msgs + [merged_assistant_msg]
        nudge = (instruction_template or "").strip() or DEFAULT_KEEP_TURN_NUDGE
        if synthetic_tool_name:
            nudge = nudge + "\n" + build_sandbox_control_instruction(
                synthetic_tool_name,
                has_prefill=True,
                unclosed_tag=unclosed_tag,
                is_keep_turn=True,
                has_callable_client_tools=has_callable_client_tools,
            )
        elif unclosed_tag:
            nudge = nudge + "\n\n" + build_cot_guard(unclosed_tag, is_keep_turn=True)
        new_msgs.append(OpenAIMessage(role="user", content=nudge))
        return new_msgs, prefill, True

    # smart 模式：将合成工具传输指令与标签守卫置于 intro 内（位于 prefill 原文之前），
    # 并穿透末尾 system 找到最后一条真实 user 消息进行无损合并，确保最终对话严格以 prefill 原文收尾！
    intro = (instruction_template or "").strip() or DEFAULT_PREFILL_INSTRUCTION
    if synthetic_tool_name:
        intro = intro + "\n" + build_sandbox_control_instruction(
            synthetic_tool_name,
            has_prefill=True,
            unclosed_tag=unclosed_tag,
            is_keep_turn=False,
            has_callable_client_tools=has_callable_client_tools,
        )
    elif unclosed_tag:
        intro = intro + "\n" + build_cot_guard(unclosed_tag, is_keep_turn=False)
    instruction = intro + "\n\n" + prefill
    join_sep = "\n\n"

    # 在 prefix_msgs 中倒序查找最后一条非 system/developer 的对话消息，若为 user 则直接合并
    last_non_sys_idx = len(prefix_msgs) - 1
    while last_non_sys_idx >= 0 and prefix_msgs[last_non_sys_idx].role in ("system", "developer"):
        last_non_sys_idx -= 1

    new_msgs = list(prefix_msgs) + trailing_system_msgs
    if last_non_sys_idx >= 0 and new_msgs[last_non_sys_idx].role == "user":
        prev_user = new_msgs.pop(last_non_sys_idx)
        if isinstance(prev_user.content, str):
            merged_u = prev_user.model_copy(update={"content": prev_user.content + join_sep + instruction})
        elif isinstance(prev_user.content, list):
            merged_list = list(prev_user.content) + [{"type": "text", "text": join_sep + instruction}]
            merged_u = prev_user.model_copy(update={"content": merged_list})
        else:
            merged_u = OpenAIMessage(role="user", content=instruction)
        new_msgs.append(merged_u)
    else:
        new_msgs.append(OpenAIMessage(role="user", content=instruction))

    return new_msgs, prefill, True


def strip_prefill_overlap(prefill: str, output: str, min_overlap: int = 4) -> str:
    """预填充智能去重：裁掉模型在输出开头复述的预填充文本或重复开启的未闭合标签。"""
    if not prefill or not output:
        return output

    pre_clean = prefill.rstrip(" \t\r\n")
    if not pre_clean:
        return output

    out_lstripped = output.lstrip(" \t\r\n")
    leading_ws_len = len(output) - len(out_lstripped)

    if output.startswith(prefill):
        return output[len(prefill):]
    if out_lstripped.startswith(pre_clean):
        rest = out_lstripped[len(pre_clean):]
        if prefill.endswith("\n") and rest.startswith("\n"):
            rest = rest[1:]
        return rest

    kmax = min(len(pre_clean), len(out_lstripped))
    effective_min = 2 if (pre_clean.endswith(">") or out_lstripped.startswith("<")) else min(min_overlap, len(pre_clean))
    for k in range(kmax, max(1, effective_min) - 1, -1):
        if pre_clean[-k:] == out_lstripped[:k]:
            rest = out_lstripped[k:]
            if prefill.endswith("\n") and rest.startswith("\n"):
                rest = rest[1:]
            return rest

    unclosed_tag = detect_unclosed_tag(prefill)
    if unclosed_tag:
        tag_pattern = re.compile(
            rf"<\s*{re.escape(unclosed_tag)}(?:\s+[^<>]*?)?\s*>",
            re.IGNORECASE,
        )
        last_tag_match = None
        for m in tag_pattern.finditer(pre_clean):
            last_tag_match = m
        if last_tag_match is not None:
            tail_from_tag = pre_clean[last_tag_match.start():]
            if out_lstripped.startswith(tail_from_tag):
                rest = out_lstripped[len(tail_from_tag):]
                if prefill.endswith("\n") and rest.startswith("\n"):
                    rest = rest[1:]
                return rest
            out_tag_match = tag_pattern.match(out_lstripped)
            if out_tag_match:
                after_out_tag = out_lstripped[out_tag_match.end():]
                after_pre_tag = pre_clean[last_tag_match.end():].lstrip(" \t\r\n")
                after_out_lstripped = after_out_tag.lstrip(" \t\r\n")
                if after_pre_tag and after_out_lstripped.startswith(after_pre_tag):
                    rest = after_out_lstripped[len(after_pre_tag):]
                else:
                    rest = after_out_tag
                    if (prefill.endswith("\n") or pre_clean.endswith(">")) and rest.startswith("\n"):
                        rest = rest[1:]
                return rest

    if leading_ws_len > 0 and prefill.endswith("\n") and output.startswith("\n"):
        return output[1:]

    return output


class PrefillDeduper:
    """流式版预填充去重器。"""

    def __init__(self, prefill: str, window_cap: int = 65536):
        self.prefill = prefill or ""
        self.window = min(len(self.prefill) + 48, window_cap) if self.prefill else 0
        self.buffer = ""
        self.done = self.window == 0
        self._unclosed_tag = detect_unclosed_tag(self.prefill) if self.prefill else None

    def feed(self, text: str) -> str:
        if self.done:
            return text
        if not text:
            return ""
        self.buffer += text
        if len(self.buffer) >= self.window or not self._still_ambiguous():
            return self._resolve()
        return ""

    def _still_ambiguous(self) -> bool:
        """判断当前已攒下的前缀是否仍可能与 prefill 构成更长的重叠。"""
        buf = self.buffer
        pre = self.prefill.rstrip(" \t\r\n")
        if not buf or not pre:
            return False

        s = buf.lstrip(" \t\r\n")
        if not s:
            return len(buf) < 32

        if len(s) >= len(pre) + 16:
            return False

        if s.startswith("<") and ">" not in s and len(s) < 48:
            return True

        if self._unclosed_tag:
            open_tok = f"<{self._unclosed_tag}>"
            if open_tok.lower().startswith(s.lower()) or s.lower().startswith(open_tok.lower()):
                if len(s) < len(pre) + len(open_tok):
                    return True

        if s in pre or pre.startswith(s):
            return True

        max_k = min(len(pre), len(s))
        for k in range(max_k, 0, -1):
            if pre.endswith(s[:k]):
                if k == len(s):
                    return True
                break
        return False

    def flush(self) -> str:
        if self.done:
            return ""
        return self._resolve()

    def _resolve(self) -> str:
        out, self.buffer, self.done = self.buffer, "", True
        return strip_prefill_overlap(self.prefill, out)
