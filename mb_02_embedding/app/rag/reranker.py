"""Cross-encoder rerank (RERANK_MODEL). Sync + CPU-bound: engine gọi qua asyncio.to_thread.

Điểm: CrossEncoder.predict với model 1 nhãn thường áp sigmoid -> 0..1 (HÃY in thử phân bố điểm
trên vài câu đúng/sai trước khi đặt ngưỡng; nếu model trả logit thì đổi ngưỡng cho phù hợp).
"""

import logging
from collections import OrderedDict
from hashlib import sha256
from threading import Lock

from mb_01_api.app.core.errors import ConfigurationError
from mb_02_embedding.app.rag.types import Hit
from mb_02_embedding.app.rag.utils import lacks_diacritics, strip_accents

log = logging.getLogger("app.rag.reranker")


class Reranker:
    def __init__(
        self, model_name: str, *, enabled: bool = True, device: str = "cpu", max_length: int = 512
    ):
        self.enabled = enabled
        self._model = None
        self._score_cache: OrderedDict[tuple[bytes, bytes], float] = OrderedDict()
        self._cache_lock = Lock()
        if enabled:
            try:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(model_name, device=device, max_length=max_length)
            except Exception as exc:  # noqa: BLE001
                raise ConfigurationError(f"Không nạp được reranker '{model_name}': {exc}") from exc

    @property
    def device_in_use(self) -> str:
        """Thiết bị mà model THỰC SỰ nằm trên (không phải thiết bị được yêu cầu trong cấu hình)."""
        if self._model is None:
            return "disabled"
        for getter in (lambda: self._model.model.device, lambda: self._model.device):
            try:
                return str(getter())
            except Exception:  # noqa: BLE001 - khác biệt giữa các phiên bản sentence-transformers
                continue
        return "unknown"

    # Cache per model instance. Hash both exact model inputs so queries and document
    # bodies are not retained, and a changed title or passage always triggers a miss.
    _CACHE_SIZE = 1024

    def _score_pairs(self, pairs: list[tuple[str, str]]) -> list[float]:
        query_key = sha256(pairs[0][0].encode()).digest()
        keys = [(query_key, sha256(passage.encode()).digest()) for _, passage in pairs]
        scores = {}
        missing = {}
        with self._cache_lock:
            for key, pair in zip(keys, pairs, strict=True):
                if key in self._score_cache:
                    scores[key] = self._score_cache[key]
                    self._score_cache.move_to_end(key)
                else:
                    missing[key] = pair

        if missing:
            # Keep inference outside the lock so cache hits never wait on a cold batch.
            predictions = self._model.predict(list(missing.values()))
            fresh = {key: float(score) for key, score in zip(missing, predictions, strict=True)}
            with self._cache_lock:
                for key, score in fresh.items():
                    self._score_cache[key] = score
                    self._score_cache.move_to_end(key)
                while len(self._score_cache) > self._CACHE_SIZE:
                    self._score_cache.popitem(last=False)
            scores.update(fresh)
        return [scores[key] for key in keys]

    def rerank(self, question: str, hits: list[Hit], top_n: int) -> list[Hit]:
        if not self.enabled or self._model is None or not hits:
            return hits[:top_n]
        # bge-reranker chấm câu hỏi KHÔNG DẤU rất kém khi nội dung có dấu (đo thực tế: 0.000 so
        # với 0.607 khi
        # bỏ dấu cả hai phía). Vậy câu không dấu thì chấm trên văn bản bỏ dấu; kết quả trả về
        # vẫn giữ nguyên
        # nội dung gốc có dấu vì ta chỉ đổi đầu vào chấm điểm.
        plain = lacks_diacritics(question)
        query = strip_accents(question) if plain else question
        pairs = [
            (query, strip_accents(f"{h.title}\n{h.text}") if plain else f"{h.title}\n{h.text}")
            for h in hits
        ]
        scores = self._score_pairs(pairs)
        for hit, score in zip(hits, scores, strict=True):
            hit.rerank_score = float(score)
        return sorted(hits, key=lambda h: h.rerank_score or 0.0, reverse=True)[:top_n]
