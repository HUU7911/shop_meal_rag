import numpy as np
import pytest

from mb_01_api.app.core.errors import ConfigurationError, EmbeddingError
from mb_02_embedding.app.embedding.embedding_service import EmbeddingService, EncodedText
from mb_02_embedding.app.embedding.text_normalizer import normalize_text


def test_encoded_text_structure():
    result = EncodedText(
        dense=[0.1, 0.2],
        sparse_indices=[1, 2],
        sparse_values=[0.5, 0.8],
    )

    assert len(result.dense) == 2
    assert len(result.sparse_indices) == len(result.sparse_values)
    assert result.has_sparse is True
    assert EncodedText(dense=[0.1]).has_sparse is False


def test_load_failure_raises_embedding_error(monkeypatch):
    import sys
    import types

    fake_st = types.ModuleType("sentence_transformers")

    def boom(*args, **kwargs):
        raise RuntimeError("missing weights")

    fake_st.SentenceTransformer = boom
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_st)
    with pytest.raises(EmbeddingError):
        EmbeddingService(model_name="unknown-model", dim=1024)


def test_invalid_dimension_raises_configuration_error(monkeypatch):
    class FakeModel:
        def encode(self, texts, **kwargs):
            return {
                "dense_vecs": np.array([[0.1, 0.2, 0.3]]),
                "lexical_weights": [{1: 0.5}],
            }

    monkeypatch.setattr(EmbeddingService, "_load", lambda self: FakeModel())
    with pytest.raises(ConfigurationError):
        EmbeddingService(model_name="BAAI/bge-m3", dim=1024)


def test_encode_error_raises_embedding_error():
    service = EmbeddingService.__new__(EmbeddingService)
    service._is_bge_m3 = False
    service._is_e5 = False
    service.dim = 3
    service.batch_size = 2
    service.device = "cpu"

    class BrokenModel:
        def encode(self, *args, **kwargs):
            raise RuntimeError("oom")

    service._model = BrokenModel()
    with pytest.raises(EmbeddingError):
        service.embed_query("Cơm gà")


def test_empty_documents():
    service = EmbeddingService.__new__(EmbeddingService)
    service._is_bge_m3 = True
    service._is_e5 = False

    assert service.embed_documents([]) == []


def test_normalize_text_and_non_string():
    assert normalize_text("  Cơm   gà  ") == "Cơm gà"
    with pytest.raises(TypeError):
        normalize_text(None)  # type: ignore[arg-type]


def test_e5_prefix_and_output():
    service = EmbeddingService.__new__(EmbeddingService)
    service._is_bge_m3 = False
    service._is_e5 = True
    service.dim = 3
    service.batch_size = 2
    service.device = "cpu"

    class FakeModel:
        def encode(self, inputs, **kwargs):
            assert inputs == ["query: Cơm gà"]
            assert kwargs["normalize_embeddings"] is True
            return np.array([[0.1, 0.2, 0.3]])

    service._model = FakeModel()

    result = service.embed_query("Cơm gà")

    assert len(result.dense) == 3
    assert result.sparse_indices == []
    assert result.sparse_values == []


def test_e5_document_prefix():
    service = EmbeddingService.__new__(EmbeddingService)
    service._is_bge_m3 = False
    service._is_e5 = True
    service.dim = 3
    service.batch_size = 2
    service.device = "cpu"

    class FakeModel:
        def encode(self, inputs, **kwargs):
            assert inputs == ["passage: Cơm gà"]
            return np.array([[0.1, 0.2, 0.3]])

    service._model = FakeModel()

    result = service.embed_documents(["Cơm gà"])

    assert len(result) == 1
    assert len(result[0].dense) == 3
