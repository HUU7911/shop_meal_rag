"""Cần qdrant-client (có trong requirements.txt); bỏ qua nếu chưa cài."""

from datetime import UTC, datetime


def test_filter_always_has_enabled_and_effective_date():
    import pytest

    pytest.importorskip("qdrant_client")
    from mb_02_embedding.app.rag.retriever import build_filter

    flt = build_filter(["FAQ", "POLICY"], category="ORDER", now=datetime(2026, 1, 1, tzinfo=UTC))
    keys = [getattr(c, "key", None) for c in flt.must]
    assert "enabled" in keys and "content_type" in keys and "category" in keys
    assert any(getattr(c, "should", None) for c in flt.must)  # nhánh effective_date
    bare = build_filter(None)
    assert [getattr(c, "key", None) for c in bare.must].count("content_type") == 0


async def test_retriever_falls_back_to_dense_when_collection_has_no_sparse():
    from types import SimpleNamespace

    import pytest

    pytest.importorskip("qdrant_client")
    from mb_02_embedding.app.embedding.embedding_service import EncodedText
    from mb_02_embedding.app.rag.retriever import Retriever

    class FakeClient:
        def __init__(self):
            self.calls = []

        async def get_collection(self, name):
            return SimpleNamespace(
                config=SimpleNamespace(
                    params=SimpleNamespace(
                        vectors={"dense": SimpleNamespace(size=3)},
                        sparse_vectors={},
                    )
                )
            )

        async def retrieve(self, *args, **kwargs):
            return []

        async def query_points(self, **kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(points=[])

    class FakeEmbedder:
        dim = 3
        model_name = "BAAI/bge-m3"

        def embed_query(self, q):
            return EncodedText(dense=[0.1, 0.2, 0.3], sparse_indices=[1], sparse_values=[0.5])

    client = FakeClient()
    retriever = Retriever(client, FakeEmbedder(), collection="kb", hybrid_enabled=True)
    await retriever.verify()
    await retriever.search("test")
    assert len(client.calls) == 1
    assert client.calls[0].get("using") == "dense"
    assert "prefetch" not in client.calls[0]
