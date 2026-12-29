"""
媒体处理、图片压缩、远程媒体安全抓取（含 SSRF 保护）与 Wire 多模态转换模块。

从原 message_processing.py 精准拆离，message_processing.py 保留同名兼容导出以确保所有既有调用方零破坏。
"""

import base64
import io
import mimetypes
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from google.genai import types

import config as app_config
from runtime_state import app_state
from signature_store import image_signature_store

try:
    from PIL import Image
except ImportError:
    Image = None


def optimize_image_bytes(image_data: bytes, original_mime: str, max_size_bytes: int = None) -> Tuple[bytes, str]:
    """输入图片压缩引擎：可在控制台配置开关/边长/质量/体积阈值。
    超过阈值的图会限制最长边并重采样，避免多轮修图卡死。"""
    if Image is None:
        return image_data, original_mime

    settings = app_state.get_settings()
    if not settings.get("img_compress_enabled", True):
        return image_data, original_mime

    if max_size_bytes is None:
        try:
            max_size_bytes = int(float(settings.get("img_compress_max_mb", 1.5)) * 1024 * 1024)
        except (TypeError, ValueError):
            max_size_bytes = int(1.5 * 1024 * 1024)
    try:
        max_dim = int(settings.get("img_compress_max_dim", 1536) or 1536)
    except (TypeError, ValueError):
        max_dim = 1536
    try:
        quality = int(settings.get("img_compress_quality", 85) or 85)
    except (TypeError, ValueError):
        quality = 85

    if len(image_data) <= max_size_bytes:
        return image_data, original_mime

    try:
        with Image.open(io.BytesIO(image_data)) as img:
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'RGBA' or img.mode == 'LA':
                    background.paste(img, mask=img.split()[-1])
                else:
                    background.paste(img)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')

            if img.width > max_dim or img.height > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            output = io.BytesIO()
            img.save(output, format='JPEG', quality=quality, optimize=True)
            opt_data = output.getvalue()

            if len(opt_data) > max_size_bytes:
                output = io.BytesIO()
                img.save(output, format='JPEG', quality=max(40, quality - 15), optimize=True)
                opt_data = output.getvalue()

            return opt_data, "image/jpeg"
    except Exception as e:
        print(f"⚠️ [图片处理] 输入图片压缩失败，已回退为原图传输：{e}")
        return image_data, original_mime


_MARKDOWN_DATA_IMAGE_RE = re.compile(
    r"!\[[^\]]*\]\(data:(image/[a-zA-Z0-9+.-]+);base64,([a-zA-Z0-9+/=]+)\)"
)

_GATEWAY_SAFETY_RATINGS_HTML_RE = re.compile(
    r"<style>\.cb\{[^<]*\}</style><details class='cb'>.*?--- Safety Ratings ---.*?</details>",
    re.DOTALL,
)


def strip_gateway_safety_ratings_html(text: str) -> str:
    """剥离网关自身在回复末尾附加的安全评分 HTML 卡片（仅用于生图历史还原，避免被误当成模型正文 Part）。"""
    if not text or "<details class='cb'>" not in text or "--- Safety Ratings ---" not in text:
        return text
    return _GATEWAY_SAFETY_RATINGS_HTML_RE.sub("", text)


def _decode_markdown_image_part(
    mime_type: str, b64_data: str, for_model_role: bool = False
) -> Optional[types.Part]:
    if not mime_type.startswith("image/"):
        return None
    raw_bytes = base64.b64decode(b64_data)
    if for_model_role:
        # 模型历史轮次中的图片：若命中原始思考签名，严禁有损压缩篡改字节，保证加密签名与原图 100% 匹配
        sig = image_signature_store.get(raw_bytes)
        if sig:
            part = types.Part.from_bytes(data=raw_bytes, mime_type=mime_type)
            try:
                part = part.model_copy(update={"thought_signature": sig})
            except Exception:
                setattr(part, "thought_signature", sig)
            return part
        opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_type)
        sig = image_signature_store.get(opt_bytes)
        part = types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime)
        if sig:
            try:
                part = part.model_copy(update={"thought_signature": sig})
            except Exception:
                setattr(part, "thought_signature", sig)
        return part
    # user 角色上传的图片：正常执行大图压缩，且绝不附加模型专属的 thought_signature
    opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_type)
    return types.Part.from_bytes(data=opt_bytes, mime_type=opt_mime)


def _split_markdown_text_and_images_to_parts(
    text: str,
    for_model_role: bool = False,
    *,
    strip_safety_html: bool = False,
) -> List[types.Part]:
    """按原文出现顺序将含 Markdown Base64 图片的字符串拆分为交错的 Gemini Parts。

    - 若文本中不含 Markdown Base64 图片，完全保持原文本不裁剪，对纯文本对话零行为变更；
    - 若文本中包含 Markdown Base64 图片，严格保留「先文后图 / 先图后文 / 多图交错」的原始顺序，
      杜绝把图后说明文字提前到 parts[0] 触发上游生图模型 400（Text part is missing a thought_signature）。
    """
    if not text:
        return []
    if strip_safety_html:
        text = strip_gateway_safety_ratings_html(text)
        if not text:
            return []
    matches = list(_MARKDOWN_DATA_IMAGE_RE.finditer(text))
    if not matches:
        return [types.Part.from_text(text=text)]

    ordered: List[types.Part] = []
    cursor = 0
    for match in matches:
        start, end = match.span()
        before = text[cursor:start]
        if before:
            before_clean = re.sub(r"[ \t]+", " ", before).strip()
            if before_clean:
                ordered.append(types.Part.from_text(text=before_clean))
        try:
            img_part = _decode_markdown_image_part(
                match.group(1), match.group(2), for_model_role=for_model_role
            )
            if img_part is not None:
                ordered.append(img_part)
        except Exception as e:
            print(f"⚠️ [图片处理] 提取 Markdown 图片失败，已跳过该图片：{e}")
        cursor = end

    tail = text[cursor:]
    if tail:
        tail_clean = re.sub(r"[ \t]+", " ", tail).strip()
        if tail_clean:
            ordered.append(types.Part.from_text(text=tail_clean))
    return ordered


def _extract_markdown_images_to_parts(
    text: str, for_model_role: bool = False
) -> Tuple[List[types.Part], str]:
    parts = []
    remaining_text = text
    matches = list(_MARKDOWN_DATA_IMAGE_RE.finditer(text))

    if matches:
        for match in reversed(matches):
            mime_type = match.group(1)
            b64_data = match.group(2)
            if not mime_type.startswith("image/"):
                continue
            try:
                part = _decode_markdown_image_part(
                    mime_type, b64_data, for_model_role=for_model_role
                )
                if part is not None:
                    parts.append(part)
                start, end = match.span()
                remaining_text = remaining_text[:start] + remaining_text[end:]
            except Exception as e:
                print(f"⚠️ [图片处理] 提取 Markdown 图片失败，已跳过该图片：{e}")
        parts.reverse()
        remaining_text = re.sub(r"[ \t]+", " ", remaining_text).strip()

    return parts, remaining_text


_MIME_BY_EXT: Dict[str, str] = {
    # Microsoft Office & OpenDocument（Gemini 4 原生支持）
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".dotx": "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    ".doc": "application/msword",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt": "application/vnd.ms-powerpoint",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    # 通用文档与文本
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".html": "text/html",
    ".htm": "text/html",
    ".json": "application/json",
    ".xml": "application/xml",
    ".rtf": "application/rtf",
    # 图像
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".heic": "image/heic",
    ".heif": "image/heif",
    # 音频
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
    ".opus": "audio/opus",
    # 视频
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpeg",
    ".avi": "video/x-msvideo",
    ".wmv": "video/x-ms-wmv",
    ".webm": "video/webm",
    ".flv": "video/x-flv",
    ".3gp": "video/3gpp",
}

_AUDIO_MIME_BY_FORMAT: Dict[str, str] = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "mpeg": "audio/mpeg",
    "ogg": "audio/ogg",
    "flac": "audio/flac",
    "aac": "audio/aac",
    "m4a": "audio/mp4",
    "mp4": "audio/mp4",
    "opus": "audio/opus",
    "webm": "audio/webm",
    "pcm16": "audio/pcm",
    "pcm": "audio/pcm",
}


def _infer_mime_type(filename: str = "", explicit_mime: str = "") -> str:
    m = (explicit_mime or "").split(";")[0].strip().lower()
    if m and "/" in m:
        return m
    fn = (filename or "").strip().lower()
    if "." in fn:
        ext = "." + fn.rsplit(".", 1)[-1]
        if ext in _MIME_BY_EXT:
            return _MIME_BY_EXT[ext]
        guessed, _ = mimetypes.guess_type(fn)
        if guessed:
            return guessed
    return "application/octet-stream"


def _decode_data_uri_or_b64(
    raw: str,
    *,
    filename: str = "",
    explicit_mime: str = "",
) -> Optional[Tuple[bytes, str]]:
    s = (raw or "").strip()
    if not s:
        return None
    if s.startswith("data:"):
        m = re.match(r"data:([^;]+);base64,(.+)", s, re.DOTALL)
        if not m:
            return None
        mime = m.group(1).split(";")[0].strip().lower() or _infer_mime_type(filename, explicit_mime)
        try:
            return base64.b64decode(m.group(2)), mime
        except Exception:
            return None
    try:
        raw_bytes = base64.b64decode(s)
        return raw_bytes, _infer_mime_type(filename, explicit_mime)
    except Exception:
        return None


def _is_youtube_url(url: str) -> bool:
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return False
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
            return bool(parsed.path and parsed.path != "/")
    except Exception:
        return False
    return False


def _extract_openai_media_part(
    part_item: Dict[str, Any],
    *,
    for_model_role: bool = False,
) -> Optional[Dict[str, Any]]:
    """解析 OpenAI content part 中的 file（PDF/Office/ODF/音视频等）与 input_audio 为统一媒体描述。
    返回:
      - {"kind": "inline", "data": bytes, "mime_type": str, "display_name": str}
      - {"kind": "uri", "file_uri": str, "mime_type": str, "display_name": str}
    """
    if not isinstance(part_item, dict):
        return None
    ptype = str(part_item.get("type") or "").strip().lower()

    if ptype == "input_audio":
        audio_obj = part_item.get("input_audio")
        if not isinstance(audio_obj, dict):
            return None
        b64_data = str(audio_obj.get("data") or "").strip()
        fmt = str(audio_obj.get("format") or "wav").strip().lower()
        if not b64_data:
            return None
        mime = _AUDIO_MIME_BY_FORMAT.get(fmt) or _infer_mime_type(f"audio.{fmt}")
        decoded = _decode_data_uri_or_b64(b64_data, explicit_mime=mime)
        if not decoded:
            return None
        raw_b, res_mime = decoded
        return {"kind": "inline", "data": raw_b, "mime_type": res_mime, "display_name": ""}

    if ptype in ("file", "document"):
        fobj = part_item.get("file") if isinstance(part_item.get("file"), dict) else part_item
        filename = str(fobj.get("filename") or fobj.get("name") or part_item.get("filename") or "").strip()
        explicit_mime = str(fobj.get("mime_type") or fobj.get("mimeType") or part_item.get("mime_type") or "").strip()
        file_url = str(
            fobj.get("file_url") or fobj.get("file_uri") or fobj.get("fileUri") or fobj.get("url") or ""
        ).strip()
        file_data = str(
            fobj.get("file_data") or fobj.get("data") or part_item.get("file_data") or ""
        ).strip()

        if file_url.startswith("gs://"):
            return {
                "kind": "uri",
                "file_uri": file_url,
                "mime_type": _infer_mime_type(filename or file_url, explicit_mime),
                "display_name": filename,
            }

        if _is_youtube_url(file_url):
            return {
                "kind": "uri",
                "file_uri": file_url,
                "mime_type": explicit_mime or "video/mp4",
                "display_name": filename,
            }

        raw_src = file_data or (file_url if file_url.startswith("data:") else "")
        if raw_src:
            decoded = _decode_data_uri_or_b64(raw_src, filename=filename, explicit_mime=explicit_mime)
            if not decoded:
                return None
            raw_b, mime = decoded
            if mime.startswith("image/") and not for_model_role:
                raw_b, mime = optimize_image_bytes(raw_b, mime)
            return {"kind": "inline", "data": raw_b, "mime_type": mime, "display_name": filename}

        if file_url.startswith(("http://", "https://")):
            fetched = fetch_remote_media(
                file_url,
                images_only=False,
                filename=filename,
                explicit_mime=explicit_mime,
            )
            if fetched:
                raw_b, mime = fetched
                if mime.startswith("image/") and not for_model_role:
                    raw_b, mime = optimize_image_bytes(raw_b, mime)
                return {"kind": "inline", "data": raw_b, "mime_type": mime, "display_name": filename}
        return None

    return None


MAX_REMOTE_IMAGE_BYTES = 20 * 1024 * 1024
MAX_REMOTE_IMAGE_REDIRECTS = 3


def _is_blocked_host(host: str) -> bool:
    import ipaddress
    import socket

    if not host:
        return True
    host = host.strip("[]")
    candidates = []
    try:
        candidates.append(ipaddress.ip_address(host))
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
        except Exception:
            return True
        for info in infos:
            try:
                candidates.append(ipaddress.ip_address(info[4][0]))
            except ValueError:
                continue
    if not candidates:
        return True
    for ip in candidates:
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
            return True
    return False


def fetch_remote_media(
    url: str,
    timeout: float = 15.0,
    *,
    images_only: bool = False,
    filename: str = "",
    explicit_mime: str = "",
) -> Optional[Tuple[bytes, str]]:
    from urllib.parse import urlparse

    check_host = not app_config.PROXY_URL
    label = "图片" if images_only else "媒体文件"
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"不支持的 URL 协议：{parsed.scheme or '(空)'}")
        if check_host and _is_blocked_host(parsed.hostname or ""):
            raise ValueError("目标地址指向内网/环回/链路本地，已拒绝")

        client_args = {"timeout": timeout, "follow_redirects": False}
        if app_config.PROXY_URL:
            client_args["proxy"] = app_config.PROXY_URL
        if getattr(app_config, "SSL_CERT_FILE", None):
            client_args["verify"] = app_config.SSL_CERT_FILE

        with httpx.Client(**client_args) as client:
            current = url
            for _ in range(MAX_REMOTE_IMAGE_REDIRECTS + 1):
                resp = client.get(current)
                if resp.is_redirect:
                    current = str(resp.next_request.url) if resp.next_request else ""
                    nxt = urlparse(current)
                    if nxt.scheme not in ("http", "https"):
                        raise ValueError(f"重定向到不支持的协议：{nxt.scheme or '(空)'}")
                    if check_host and _is_blocked_host(nxt.hostname or ""):
                        raise ValueError("重定向指向内网/环回/链路本地，已拒绝")
                    continue

                resp.raise_for_status()
                raw_header_mime = resp.headers.get("content-type", "").split(";")[0].strip().lower()
                if images_only:
                    mime = raw_header_mime or "image/jpeg"
                    if not mime.startswith("image/"):
                        raise ValueError(f"响应不是图片（content-type={mime}）")
                else:
                    if explicit_mime:
                        mime = _infer_mime_type(filename or current, explicit_mime)
                    elif raw_header_mime and raw_header_mime not in ("application/octet-stream", "binary/octet-stream"):
                        mime = raw_header_mime
                    else:
                        mime = _infer_mime_type(filename or current, "")
                data = resp.content
                if len(data) > MAX_REMOTE_IMAGE_BYTES:
                    raise ValueError(
                        f"{label}超过 {MAX_REMOTE_IMAGE_BYTES // (1024 * 1024)}MB 上限（{len(data)} 字节）"
                    )
                return data, mime
            raise ValueError("重定向次数过多")
    except Exception as e:
        print(f"⚠️ [{label}处理] 获取远程{label}失败，已跳过：{url[:120]}，原因：{e}")
        return None


def fetch_remote_image(url: str, timeout: float = 10.0) -> Optional[Tuple[bytes, str]]:
    return fetch_remote_media(url, timeout=timeout, images_only=True)


def _wire_image_part(raw_bytes: bytes, mime_type: str, for_model_role: bool = False) -> Dict[str, Any]:
    if for_model_role:
        sig = image_signature_store.get(raw_bytes)
        if sig:
            return {
                "inlineData": {
                    "mimeType": mime_type,
                    "data": base64.b64encode(raw_bytes).decode("utf-8"),
                },
                "thoughtSignature": base64.b64encode(sig).decode("ascii") if isinstance(sig, bytes) else str(sig),
            }
        opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_type)
        sig = image_signature_store.get(opt_bytes)
        res = {
            "inlineData": {
                "mimeType": opt_mime,
                "data": base64.b64encode(opt_bytes).decode("utf-8"),
            }
        }
        if sig:
            res["thoughtSignature"] = base64.b64encode(sig).decode("ascii") if isinstance(sig, bytes) else str(sig)
        return res

    opt_bytes, opt_mime = optimize_image_bytes(raw_bytes, mime_type)
    return {
        "inlineData": {
            "mimeType": opt_mime,
            "data": base64.b64encode(opt_bytes).decode("utf-8"),
        }
    }


def openai_content_to_wire_parts(
    content: Any,
    for_model_role: bool = False,
    *,
    strip_safety_html: bool = False,
) -> List[Dict[str, Any]]:
    parts: List[Dict[str, Any]] = []
    if content is None:
        return parts

    def _add_text_with_inline_images(text: str):
        if not text:
            return
        ordered_parts = _split_markdown_text_and_images_to_parts(
            text,
            for_model_role=for_model_role,
            strip_safety_html=strip_safety_html,
        )
        for op in ordered_parts:
            blob = getattr(op, "inline_data", None)
            if blob is not None and getattr(blob, "data", None):
                data = blob.data
                if isinstance(data, bytes):
                    data = base64.b64encode(data).decode("utf-8")
                wire_part = {"inlineData": {"mimeType": getattr(blob, "mime_type", "image/jpeg"),
                                            "data": data}}
                sig = getattr(op, "thought_signature", None) if for_model_role else None
                if sig:
                    wire_part["thoughtSignature"] = base64.b64encode(sig).decode("ascii") if isinstance(sig, bytes) else str(sig)
                parts.append(wire_part)
            else:
                txt_val = getattr(op, "text", None)
                if txt_val:
                    parts.append({"text": txt_val})

    if isinstance(content, str):
        _add_text_with_inline_images(content)
        return parts

    if isinstance(content, list):
        for item in content:
            if hasattr(item, "model_dump"):
                item = item.model_dump()
            if isinstance(item, str):
                _add_text_with_inline_images(item)
                continue
            if not isinstance(item, dict):
                text_attr = getattr(item, "text", None)
                if isinstance(text_attr, str):
                    _add_text_with_inline_images(text_attr)
                continue

            item_type = item.get("type", "")
            if item_type == "text":
                _add_text_with_inline_images(item.get("text", ""))
            elif item_type == "image_url":
                url = item.get("image_url", {})
                if isinstance(url, dict):
                    url = url.get("url", "")
                if not isinstance(url, str) or not url:
                    continue
                if url.startswith("data:"):
                    m = re.match(r"data:([^;]+);base64,(.+)", url, re.DOTALL)
                    if m:
                        mime_type, b64_data = m.groups()
                        mime_norm = mime_type.split(";")[0].strip().lower()
                        try:
                            raw_b = base64.b64decode(b64_data)
                            if not mime_norm.startswith("image/"):
                                parts.append({
                                    "inlineData": {
                                        "mimeType": mime_norm,
                                        "data": base64.b64encode(raw_b).decode("utf-8"),
                                    }
                                })
                            else:
                                parts.append(
                                    _wire_image_part(raw_b, mime_norm, for_model_role=for_model_role)
                                )
                        except Exception as e:
                            print(f"⚠️ [图片处理] 解析内联图片失败，已跳过：{e}")
                elif url.startswith("gs://"):
                    parts.append({"fileData": {"mimeType": _infer_mime_type(url), "fileUri": url}})
                elif url.startswith("http"):
                    fetched = fetch_remote_image(url)
                    if fetched:
                        parts.append(_wire_image_part(*fetched, for_model_role=for_model_role))
            elif item_type in ("file", "document", "input_audio"):
                media = _extract_openai_media_part(item, for_model_role=for_model_role)
                if media:
                    if media["kind"] == "inline":
                        parts.append({
                            "inlineData": {
                                "mimeType": media["mime_type"],
                                "data": base64.b64encode(media["data"]).decode("utf-8"),
                            }
                        })
                    elif media["kind"] == "uri":
                        parts.append({
                            "fileData": {
                                "mimeType": media["mime_type"],
                                "fileUri": media["file_uri"],
                            }
                        })
    return parts
