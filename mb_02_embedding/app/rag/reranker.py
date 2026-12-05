"""Cross-encoder rerank (RERANK_MODEL). Sync + CPU-bound: engine gọi qua asyncio.to_thread.

Điểm: CrossEncoder.predict với model 1 nhãn thường áp sigmoid -> 0..1 (HÃY in thử phân bố điểm
trên vài câu đúng/sai trước khi đặt ngưỡng; nếu model trả logit thì đổi ngưỡng cho phù hợp).
"""
import logging

from mb_01_api.app.core.errors import ConfigurationError
from mb_02_embedding.app.rag.types import Hit
from mb_02_embedding.app.rag.utils import lacks_diacritics, strip_accents

log = logging.getLogger("app.rag.reranker")


class Reranker:
    def __init__(self, model_name: str, *, enabled: bool = True, device: str = "cpu", max_length: int = 512):
        self.enabled = enabled
        self._model = None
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

    def rerank(self, question: str, hits: list[Hit], top_n: int) -> list[Hit]:
        if not self.enabled or self._model is None or not hits:
            return hits[:top_n]
        # bge-reranker chấm câu hỏi KHÔNG DẤU rất kém khi nội dung có dấu (đo thực tế: 0.000 so với 0.607 khi
        # bỏ dấu cả hai phía). Vậy câu không dấu thì chấm trên văn bản bỏ dấu; kết quả trả về vẫn giữ nguyên
        # nội dung gốc có dấu vì ta chỉ đổi đầu vào chấm điểm.
        plain = lacks_diacritics(question)
        query = strip_accents(question) if plain else question
        pairs = [(query, strip_accents(f"{h.title}\n{h.text}") if plain else f"{h.title}\n{h.text}")
                 for h in hits]
        scores = self._model.predict(pairs)
        for hit, score in zip(hits, scores):
            hit.rerank_score = float(score)
        return sorted(hits, key=lambda h: h.rerank_score or 0.0, reverse=True)[:top_n]