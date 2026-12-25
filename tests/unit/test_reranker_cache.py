"""Regression checks for the per-reranker content cache."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace

import pytest

from mb_02_embedding.app.rag.reranker import Reranker


def make_ranker():
    ranker = Reranker("fake", enabled=False)
    ranker.enabled = True
    batches = []

    def predict(pairs):
        batches.append(pairs)
        return [float(len(text)) for _, text in pairs]

    ranker._model = SimpleNamespace(predict=predict)
    return ranker, batches


def hit(text, title="Menu"):
    return SimpleNamespace(title=title, text=text, rerank_score=None)


def test_repeat_and_partial_hits_keep_order_and_use_fresh_hit_objects():
    ranker, batches = make_ranker()
    a, b, c = hit("a"), hit("bb"), hit("a")
    assert ranker.rerank("menu", [a, b, c], 2) == [b, a]
    assert len(batches[0]) == 2
    assert c.rerank_score == a.rerank_score
    new = hit("bb")
    assert ranker.rerank("menu", [new], 1)[0] is new
    assert new.rerank_score == b.rerank_score
    edited = hit("bbb")
    assert ranker.rerank("menu", [new, edited], 1) == [edited]
    assert len(batches) == 2
    assert batches[-1] == [("menu", "menu\nbbb")]


def test_cache_is_lru_and_scoped_to_model_title_and_query():
    ranker, batches = make_ranker()
    ranker._CACHE_SIZE = 2
    for q, title in [
        ("menu", "Menu"),
        ("menu", "Shop"),
        ("menu", "Menu"),
        ("gia", "Menu"),
        ("menu", "Menu"),
        ("menu", "Shop"),
    ]:
        ranker.rerank(q, [hit("a", title)], 1)
    assert len(batches) == 4
    assert len(ranker._score_cache) == 2
    other, calls = make_ranker()
    other.rerank("menu", [hit("a", "Shop")], 1)
    assert len(calls) == 1


def test_bad_prediction_count_never_poison_cache():
    ranker, _ = make_ranker()
    ranker._model.predict = lambda pairs: [0.1]
    with pytest.raises(ValueError):
        ranker.rerank("menu", [hit("a"), hit("b")], 2)
    assert not ranker._score_cache


def test_warm_hits_can_run_concurrently_with_inference():
    ranker, _ = make_ranker()
    ranker.rerank("menu", [hit("a")], 1)
    started, release = Event(), Event()

    def predict(pairs):
        started.set()
        assert release.wait(5)
        return [0.0]

    ranker._model.predict = predict
    with ThreadPoolExecutor(max_workers=2) as pool:
        cold = pool.submit(ranker.rerank, "menu", [hit("b")], 1)
        try:
            assert started.wait(5)
            warm = pool.submit(ranker.rerank, "menu", [hit("a")], 1)
            assert warm.result(timeout=3)[0].rerank_score == 6.0
        finally:
            release.set()
        assert cold.result()[0].rerank_score == 0.0
