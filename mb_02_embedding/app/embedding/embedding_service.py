"""EmbeddingService DÙNG CHUNG cho rag (query) và ingestion (document).

Hai backend, chọn theo tên model:
  * "bge-m3"  -> FlagEmbedding.BGEM3FlagModel: dense + sparse trong 1 lần encode (hybrid).
  * khác      -> sentence-transformers: dense + sparse từ khóa cho MiniLM khi bật hybrid.
                 Model họ e5 tự thêm tiền tố "query: " / "passage: " tại đây.

Hiệu năng: encode là CPU-bound -> code async PHẢI gọi qua asyncio.to_thread (Retriever đã làm).
Lưu ý: API của FlagEmbedding thay đổi giữa các version; nếu khởi tạo lỗi hãy đối chiếu tài liệu
version đã cài.
"""

import logging
import math
import re
import threading
import unicodedata
import zlib
from collections import Counter, OrderedDict
from dataclasses import dataclass, field

from mb_01_api.app.core.errors import ConfigurationError, EmbeddingError
from mb_02_embedding.app.embedding.text_normalizer import normalize_text

log = logging.getLogger("app.embedding")


@dataclass
class EncodedText:
    dense: list[float]
    sparse_indices: list[int] = field(default_factory=list)
    sparse_values: list[float] = field(default_factory=list)

    @property
    def has_sparse(self) -> bool:
        return bool(self.sparse_indices)


def lexical_weights(text: str) -> tuple[list[int], list[float]]:
    """Stable word indices and L2-normalized log TF, shared by queries and documents."""
    folded = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    plain = "".join(ch for ch in folded if not unicodedata.combining(ch))
    words = re.findall(r"[^\W_]+", plain)
    counts = Counter(zlib.crc32(word.encode("utf-8")) for word in words)
    indices = sorted(counts)
    values = [1 + math.log(counts[i]) for i in indices]
    norm = math.hypot(*values)
    return indices, [v / norm for v in values]


class EmbeddingService:
    def __init__(
        self,
        model_name: str,
        dim: int,
        device: str = "cpu",
        batch_size: int = 16,
        max_length: int = 512,
        lexical: bool = False,
    ):
        self.model_name, self.dim, self.device = model_name, dim, device
        self.batch_size, self.max_length = batch_size, max_length
        lowered = model_name.lower()
        self._is_bge_m3 = "bge-m3" in lowered
        self._lexical = lexical and "minilm" in lowered
        self._is_e5 = "e5" in lowered
        self._cache_lock = threading.Lock()
        self._query_cache: OrderedDict[str, EncodedText] = OrderedDict()
        self._model = self._load()
        self._check_dim()

    # ---------- khởi tạo ----------
    def _load(self):
        try:
            if self._is_bge_m3:
                from FlagEmbedding import BGEM3FlagModel

                use_fp16 = self.device != "cpu"
                for kwargs in ({"devices": [self.device]}, {"device": self.device}, {}):
                    try:
                        return BGEM3FlagModel(self.model_name, use_fp16=use_fp16, **kwargs)
                    except TypeError:  # khác chữ ký giữa các version
                        continue
                raise EmbeddingError(
                    "Không khởi tạo được BGEM3FlagModel (kiểm tra version FlagEmbedding)"
                )
            from sentence_transformers import SentenceTransformer

            return SentenceTransformer(self.model_name, device=self.device)
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(
                f"Không nạp được embedding model '{self.model_name}': {exc}"
            ) from exc

    def _check_dim(self) -> None:
        probe = self.embed_query("kiểm tra kích thước vector")
        if len(probe.dense) != self.dim:
            raise ConfigurationError(
                f"EMBEDDING_DIM={self.dim} nhưng model "
                f"'{self.model_name}' trả vector {len(probe.dense)} chiều"
            )

    @property
    def supports_sparse(self) -> bool:
        return self._is_bge_m3 or getattr(self, "_lexical", False)

    # ---------- API ----------
    def embed_query(self, text: str) -> EncodedText:
        prefixed = self._prefix(text, "query: ")
        cache = getattr(self, "_query_cache", None)
        lock = getattr(self, "_cache_lock", None)
        if cache is not None and lock is not None:
            with lock:
                hit = cache.get(prefixed)
                if hit is not None:
                    cache.move_to_end(prefixed)
                    return hit
        encoded = self._encode([prefixed])[0]
        if cache is not None and lock is not None:
            with lock:
                cache[prefixed] = encoded
                if len(cache) > 256:
                    cache.popitem(last=False)
        return encoded

    def embed_documents(self, texts: list[str]) -> list[EncodedText]:
        if not texts:
            return []
        return self._encode([self._prefix(t, "passage: ") for t in texts])

    # ---------- nội bộ ----------
    def _prefix(self, text: str, prefix: str) -> str:
        text = normalize_text(text)
        return prefix + text if self._is_e5 else text

    def _encode(self, texts: list[str]) -> list[EncodedText]:
        try:
            if self._is_bge_m3:
                out = self._model.encode(
                    texts,
                    batch_size=self.batch_size,
                    max_length=self.max_length,
                    return_dense=True,
                    return_sparse=True,
                    return_colbert_vecs=False,
                )
                result = []
                for dense, weights in zip(out["dense_vecs"], out["lexical_weights"], strict=True):
                    items = sorted((int(k), float(v)) for k, v in weights.items())
                    result.append(
                        EncodedText(
                            dense=[float(x) for x in dense],
                            sparse_indices=[k for k, _ in items],
                            sparse_values=[v for _, v in items],
                        )
                    )
                return result
            vectors = self._model.encode(
                texts, batch_size=self.batch_size, normalize_embeddings=True
            )
            result = []
            for text, vector in zip(texts, vectors, strict=True):
                encoded = EncodedText(dense=[float(x) for x in vector])
                if getattr(self, "_lexical", False):
                    encoded.sparse_indices, encoded.sparse_values = lexical_weights(text)
                result.append(encoded)
            return result
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"Lỗi khi encode: {exc}") from exc
