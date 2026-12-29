"""Short-lived fallback storage for Gemini thought-signature topology.

OpenAI-compatible responses carry signatures in ``extra_content.google``. This
store is deliberately only a fallback for clients that strip that extension. A
record has three possible states because ``None`` alone is ambiguous:

* ``SIGNED``: this exact function-call part carried a signature.
* ``UNSIGNED_FOLLOWER``: this was a later call in a parallel batch and must stay
  unsigned when replayed.
* ``UNKNOWN``: signature topology was lost; validation may need the documented
  skip sentinel for the first call of a step.
"""

import base64
import hashlib
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, Union

SKIP_VALIDATOR_SENTINEL = b"skip_thought_signature_validator"

DEFAULT_TTL_SECONDS = 72 * 60 * 60
DEFAULT_MAX_ENTRIES = 20000


class SignatureState(str, Enum):
    SIGNED = "signed"
    UNSIGNED_FOLLOWER = "unsigned_follower"
    NO_THOUGHT = "no_thought"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class SignatureRecord:
    state: SignatureState
    signature: Optional[bytes] = None
    upstream_id: bool = False

    def __post_init__(self) -> None:
        if self.state is SignatureState.SIGNED and not self.signature:
            raise ValueError("signed signature records require signature bytes")
        if self.state is not SignatureState.SIGNED and self.signature is not None:
            raise ValueError("unsigned/unknown signature records cannot carry bytes")


class SignatureStore:
    """Thread-safe tool_call_id -> :class:`SignatureRecord` TTL/LRU cache."""

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 max_entries: int = DEFAULT_MAX_ENTRIES):
        self._ttl = ttl_seconds
        self._max = max_entries
        self._lock = threading.Lock()
        self._data: "OrderedDict[str, tuple[float, SignatureRecord]]" = OrderedDict()

    def put_record(self, call_id: str, record: SignatureRecord) -> None:
        if not call_id:
            return
        now = time.time()
        with self._lock:
            self._data[call_id] = (now, record)
            self._data.move_to_end(call_id)
            self._evict(now)

    def put(self, call_id: str, signature: Optional[bytes], *, upstream_id: bool = False) -> None:
        """Backward-compatible signed-record writer."""
        if signature:
            self.put_record(call_id, SignatureRecord(SignatureState.SIGNED, signature, upstream_id=upstream_id))

    def put_unsigned_follower(self, call_id: str, *, upstream_id: bool = False) -> None:
        self.put_record(call_id, SignatureRecord(SignatureState.UNSIGNED_FOLLOWER, upstream_id=upstream_id))

    def put_no_thought(self, call_id: str, *, upstream_id: bool = False) -> None:
        self.put_record(call_id, SignatureRecord(SignatureState.NO_THOUGHT, upstream_id=upstream_id))

    def put_unknown(self, call_id: str, *, upstream_id: bool = False) -> None:
        self.put_record(call_id, SignatureRecord(SignatureState.UNKNOWN, upstream_id=upstream_id))

    def is_upstream_id(self, call_id: str) -> bool:
        """Return True when this tool_call_id was originally issued by upstream Gemini."""
        record = self.get_record(call_id)
        return bool(record and record.upstream_id)

    def get_record(self, call_id: str) -> Optional[SignatureRecord]:
        if not call_id:
            return None
        now = time.time()
        with self._lock:
            item = self._data.get(call_id)
            if item is None:
                return None
            ts, record = item
            if now - ts > self._ttl:
                self._data.pop(call_id, None)
                return None
            self._data.move_to_end(call_id)
            return record

    def get(self, call_id: str) -> Optional[bytes]:
        """Backward-compatible accessor returning bytes only for signed calls."""
        record = self.get_record(call_id)
        if record and record.state is SignatureState.SIGNED:
            return record.signature
        return None

    def _evict(self, now: float) -> None:
        while self._data:
            oldest_key = next(iter(self._data))
            ts, _ = self._data[oldest_key]
            if now - ts > self._ttl:
                self._data.pop(oldest_key, None)
                continue
            break
        while len(self._data) > self._max:
            self._data.popitem(last=False)

    def stats(self) -> dict:
        with self._lock:
            states = {state.value: 0 for state in SignatureState}
            for _, record in self._data.values():
                states[record.state.value] += 1
            return {"entries": len(self._data), "ttl_seconds": self._ttl,
                    "max_entries": self._max, "states": states}

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


signature_store = SignatureStore()


class ImageSignatureStore:
    """线程安全的图片哈希 (SHA-256) -> 思考签名 (thought_signature) TTL/LRU 缓存。
    
    用于在多轮生图/修图对话中，自动为客户端回传的历史图片恢复原生 thought_signature，
    解决 OpenAI 格式客户端剥离 Google 扩展字段后上游报错 400 (Image part is missing a thought_signature)。
    """

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 max_entries: int = DEFAULT_MAX_ENTRIES):
        self._ttl = ttl_seconds
        self._max = max_entries
        self._lock = threading.Lock()
        self._data: "OrderedDict[str, tuple[float, bytes]]" = OrderedDict()

    @staticmethod
    def _hash(data: Union[bytes, str]) -> str:
        if isinstance(data, str):
            data = data.encode("utf-8")
        return hashlib.sha256(data).hexdigest()

    def put(self, image_data: Union[bytes, str], signature: Optional[Union[bytes, str]]) -> None:
        if not image_data or not signature:
            return
        if isinstance(signature, str):
            try:
                sig_bytes = base64.b64decode(signature)
            except Exception:
                sig_bytes = signature.encode("utf-8")
        else:
            sig_bytes = signature

        h = self._hash(image_data)
        now = time.time()
        with self._lock:
            self._data[h] = (now, sig_bytes)
            self._data.move_to_end(h)
            self._evict(now)

    def get(self, image_data: Union[bytes, str]) -> Optional[bytes]:
        if not image_data:
            return None
        h = self._hash(image_data)
        now = time.time()
        with self._lock:
            item = self._data.get(h)
            if item is None:
                return None
            ts, sig_bytes = item
            if now - ts > self._ttl:
                self._data.pop(h, None)
                return None
            self._data.move_to_end(h)
            return sig_bytes

    def _evict(self, now: float) -> None:
        while self._data:
            oldest_key = next(iter(self._data))
            ts, _ = self._data[oldest_key]
            if now - ts > self._ttl:
                self._data.pop(oldest_key, None)
                continue
            break
        while len(self._data) > self._max:
            self._data.popitem(last=False)

    def stats(self) -> dict:
        with self._lock:
            return {"entries": len(self._data), "ttl_seconds": self._ttl, "max_entries": self._max}

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


image_signature_store = ImageSignatureStore()


_MODEL_SUFFIX_RE = re.compile(r"-think-(?:minimal|low|medium|high|xhigh|off|none)$")


def _normalize_model_key(model_name: str) -> str:
    n = (model_name or "").strip().lower()
    if "/" in n:
        n = n.rsplit("/", 1)[-1]
    while True:
        changed = False
        for suf in ("-search", "-1k", "-2k", "-4k", "-512"):
            if n.endswith(suf):
                n = n[: -len(suf)]
                changed = True
        m = _MODEL_SUFFIX_RE.search(n)
        if m:
            n = n[: m.start()]
            changed = True
        if not changed:
            break
    return n


class TextSignatureStore:
    """线程安全的 (基础模型名, 纯文本回复 SHA-256) -> (thought_signature, part_kind) TTL/LRU 缓存。

    仅缓存非抗截断、无预填充、正常结束（STOP）的原生纯文本助手回复思考签名，用于在 OpenAI 前端剥离
    extra_content 时，按同模型、原 Part 边界（text / signature_only）安全恢复跨轮思考签名：
    - 严禁跨模型回放（按规范化基础模型名隔离键空间）；
    - 不缓存 compose_reply 合成工具、预填充拼接、安全评分后缀或异常中断回复，且开启抗截断时禁止读取；
    - 忽略过短通用文本（< 20 字符）以防误命中预设固定确认楼层或短句片段。
    """

    MIN_TEXT_CHARS = 20

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 max_entries: int = DEFAULT_MAX_ENTRIES):
        self._ttl = ttl_seconds
        self._max = max_entries
        self._lock = threading.Lock()
        self._data: "OrderedDict[str, tuple[float, bytes, str]]" = OrderedDict()

    @classmethod
    def _make_key(cls, model_name: str, text: str) -> Optional[str]:
        norm_model = _normalize_model_key(model_name)
        norm_text = (text or "").strip()
        if not norm_model or len(norm_text) < cls.MIN_TEXT_CHARS:
            return None
        digest = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()
        return f"{norm_model}\0{digest}"

    def put(
        self,
        model_name: str,
        text: str,
        signature: Optional[Union[bytes, str]],
        part_kind: str = "text",
    ) -> None:
        if not signature or part_kind not in ("text", "signature_only"):
            return
        key = self._make_key(model_name, text)
        if not key:
            return
        if isinstance(signature, str):
            try:
                sig_bytes = base64.b64decode(signature, validate=True)
            except Exception:
                sig_bytes = signature.encode("utf-8")
        else:
            sig_bytes = signature
        if not sig_bytes:
            return

        now = time.time()
        with self._lock:
            self._data[key] = (now, sig_bytes, part_kind)
            self._data.move_to_end(key)
            self._evict(now)

    def get(self, model_name: str, text: str) -> Tuple[Optional[bytes], Optional[str]]:
        key = self._make_key(model_name, text)
        if not key:
            return None, None
        now = time.time()
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None, None
            ts, sig_bytes, part_kind = item
            if now - ts > self._ttl:
                self._data.pop(key, None)
                return None, None
            self._data.move_to_end(key)
            return sig_bytes, part_kind

    def _evict(self, now: float) -> None:
        while self._data:
            oldest_key = next(iter(self._data))
            ts, _, _ = self._data[oldest_key]
            if now - ts > self._ttl:
                self._data.pop(oldest_key, None)
                continue
            break
        while len(self._data) > self._max:
            self._data.popitem(last=False)

    def stats(self) -> dict:
        with self._lock:
            return {"entries": len(self._data), "ttl_seconds": self._ttl, "max_entries": self._max}

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


text_signature_store = TextSignatureStore()


class ImageLeadTextSignatureStore:
    """线程安全的生图轮次前置文本思考签名 TTL/LRU 缓存。

    专用于生图模型（如 Nano Banana / Gemini 3+ Image）：Google 强校验历史 model 轮次中
    排在图片之前的第一个非思考文本 Part（或生图对话中的纯文本轮次）必须携带 thought_signature。
    完全独立于普通文字模型的 TextSignatureStore，不改变任何文本模型签名缓存语义：
    - 优先按 (规范化模型名, 首图 SHA-256, 前置文本 SHA-256) 精确绑定，支持任意长度短句且零碰撞；
    - 同步写入 (规范化模型名, "", 前置文本 SHA-256) 作为纯文本轮次或客户端重编码图片时的二级索引。
    """

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 max_entries: int = DEFAULT_MAX_ENTRIES):
        self._ttl = ttl_seconds
        self._max = max_entries
        self._lock = threading.Lock()
        self._data: "OrderedDict[str, tuple[float, bytes]]" = OrderedDict()

    @staticmethod
    def _sha256(data: Union[bytes, str]) -> str:
        if isinstance(data, str):
            data = data.encode("utf-8")
        return hashlib.sha256(data).hexdigest()

    @classmethod
    def _make_key(
        cls,
        model_name: str,
        text: str,
        image_data: Optional[Union[bytes, str]] = None,
    ) -> Optional[str]:
        norm_model = _normalize_model_key(model_name)
        norm_text = (text or "").strip()
        if not norm_model or not norm_text:
            return None
        img_hash = cls._sha256(image_data) if image_data else ""
        txt_hash = cls._sha256(norm_text)
        return f"{norm_model}\0{img_hash}\0{txt_hash}"

    @staticmethod
    def _to_sig_bytes(signature: Optional[Union[bytes, str]]) -> Optional[bytes]:
        if not signature:
            return None
        if isinstance(signature, str):
            try:
                return base64.b64decode(signature, validate=True)
            except Exception:
                return signature.encode("utf-8")
        return signature

    def put(
        self,
        model_name: str,
        text: str,
        signature: Optional[Union[bytes, str]],
        *,
        image_data: Optional[Union[bytes, str]] = None,
        alt_image_data: Optional[Union[bytes, str]] = None,
    ) -> None:
        sig_bytes = self._to_sig_bytes(signature)
        if not sig_bytes:
            return
        keys = []
        if image_data:
            k_img = self._make_key(model_name, text, image_data)
            if k_img:
                keys.append(k_img)
        if alt_image_data and alt_image_data != image_data:
            k_alt = self._make_key(model_name, text, alt_image_data)
            if k_alt:
                keys.append(k_alt)
        k_plain = self._make_key(model_name, text, None)
        if k_plain:
            keys.append(k_plain)
        if not keys:
            return
        now = time.time()
        with self._lock:
            for k in keys:
                self._data[k] = (now, sig_bytes)
                self._data.move_to_end(k)
            self._evict(now)

    def get(
        self,
        model_name: str,
        text: str,
        *,
        first_image_bytes: Optional[Union[bytes, str]] = None,
    ) -> Optional[bytes]:
        candidates = []
        if first_image_bytes:
            k_img = self._make_key(model_name, text, first_image_bytes)
            if k_img:
                candidates.append(k_img)
        k_plain = self._make_key(model_name, text, None)
        if k_plain:
            candidates.append(k_plain)
        if not candidates:
            return None
        now = time.time()
        with self._lock:
            for k in candidates:
                item = self._data.get(k)
                if item is None:
                    continue
                ts, sig_bytes = item
                if now - ts > self._ttl:
                    self._data.pop(k, None)
                    continue
                self._data.move_to_end(k)
                return sig_bytes
            return None

    def _evict(self, now: float) -> None:
        while self._data:
            oldest_key = next(iter(self._data))
            ts, _ = self._data[oldest_key]
            if now - ts > self._ttl:
                self._data.pop(oldest_key, None)
                continue
            break
        while len(self._data) > self._max:
            self._data.popitem(last=False)

    def stats(self) -> dict:
        with self._lock:
            return {"entries": len(self._data), "ttl_seconds": self._ttl, "max_entries": self._max}

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


image_lead_text_signature_store = ImageLeadTextSignatureStore()

