"""Kiểm tra khóa nội bộ, hợp đồng JSON, chính sách khách và SSE của /internal/rag/*."""

import json

import pytest
from fastapi.testclient import TestClient

from mb_01_api.app.core.config import get_settings
from mb_01_api.app.main import create_app
from mb_01_api.app.schemas.chat_schema import Intent, SourceItem, SourceType
from mb_01_api.app.services.mock_rag_engine import MockRAGEngine
from mb_02_embedding.app.rag.types import RAGEvent, RAGResult, RAGTrace, RetrievedChunk

PREFIX = "/api/v1/chatbot/internal/rag"
KEY = "internal-secret"
HEADERS = {"X-Internal-Key": KEY}


class SpyRAG(MockRAGEngine):
    def __init__(self):
        super().__init__()
        self.requests = []

    async def invoke(self, request):
        self.requests.append(request)
        return await super().invoke(request)


class LeakyOrderRAG:
    """RAGEngine lỗi: trả dữ liệu đơn hàng cho cả khách."""

    async def invoke(self, request):
        src = SourceItem(type=SourceType.ORDER, id="123", title="Đơn #123")
        return RAGResult(
            "Đơn #123 đang được giao", Intent.ORDER_STATUS, [src], RAGTrace(model="x"), None
        )

    async def stream(self, request):
        result = await self.invoke(request)
        yield RAGEvent("sources", result.sources)
        yield RAGEvent("done", result)


class FailingStreamRAG:
    async def invoke(self, request):
        raise AssertionError("không dùng")

    async def stream(self, request):
        yield RAGEvent("token", "Xin ")
        yield RAGEvent("error", "LLM sập")


class CrashingRAG:
    async def invoke(self, request):
        raise RuntimeError("chi tiết nội bộ không được lộ")

    async def stream(self, request):
        raise RuntimeError("chi tiết nội bộ không được lộ")
        yield  # pragma: no cover


def make_client(monkeypatch, rag, *, key=KEY, max_len=1000) -> TestClient:
    for k, v in {
        "API_PREFIX": "/api/v1/chatbot",
        "INTERNAL_API_KEY": key,
        "APP_ENV": "development",
        "MESSAGE_MAX_LENGTH": str(max_len),
        "JWT_ALGORITHM": "HS256",
        "JWT_SECRET": "x" * 48,
        "JWT_PUBLIC_KEY": "",
    }.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    app = create_app()
    app.state.rag_engine = rag
    return TestClient(app)


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


# ---------------- khóa nội bộ ----------------
@pytest.mark.parametrize(
    "headers", [{}, {"X-Internal-Key": "sai"}, {"Authorization": "Bearer abc.def.ghi"}]
)
@pytest.mark.parametrize("path", ["/answer", "/stream"])
def test_requires_valid_internal_key(monkeypatch, headers, path):
    client = make_client(monkeypatch, SpyRAG())
    r = client.post(PREFIX + path, json={"question": "Có được hủy đơn không?"}, headers=headers)
    assert r.status_code == 401


def test_fails_closed_when_internal_key_not_configured(monkeypatch):
    client = make_client(monkeypatch, SpyRAG(), key="")
    r = client.post(
        PREFIX + "/answer", json={"question": "xin chào"}, headers={"X-Internal-Key": ""}
    )
    assert r.status_code == 401
    r = client.post(PREFIX + "/answer", json={"question": "xin chào"}, headers=HEADERS)
    assert r.status_code == 401


# ---------------- /answer ----------------
def test_answer_returns_contract_shape(monkeypatch):
    client = make_client(monkeypatch, SpyRAG())
    r = client.post(
        PREFIX + "/answer", headers=HEADERS, json={"question": "Có được hủy đơn không?"}
    )
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "intent", "sources", "metadata", "trace"}
    assert body["intent"] == "FAQ_POLICY" and body["sources"][0]["type"] == "POLICY"
    assert set(body["metadata"]) == {"model", "promptVersion", "retrievalCount", "fallback"}
    assert isinstance(body["trace"], dict)


def test_user_roles_and_history_are_forwarded(monkeypatch):
    spy = SpyRAG()
    client = make_client(monkeypatch, spy)
    payload = {
        "question": "  Món cơm nào dưới 50k?  ",
        "history": [
            {"role": "user", "content": "xin chào"},
            {"role": "assistant", "content": "chào bạn"},
        ],
        "user": {"id": "u-1", "roles": ["ROLE_user", " admin "], "token": "jwt-nguoi-dung"},
    }
    assert client.post(PREFIX + "/answer", headers=HEADERS, json=payload).status_code == 200
    (req,) = spy.requests
    assert req.question == "Món cơm nào dưới 50k?"
    assert [(h.role, h.content) for h in req.history] == [
        ("user", "xin chào"),
        ("assistant", "chào bạn"),
    ]
    assert req.user.user_id == "u-1" and req.user.roles == ("USER", "ADMIN")
    assert req.user.token == "jwt-nguoi-dung" and not req.user.is_guest


@pytest.mark.parametrize("user", [None, {}, {"id": None}, {"id": "  "}])
def test_missing_or_blank_user_is_guest(monkeypatch, user):
    spy = SpyRAG()
    client = make_client(monkeypatch, spy)
    payload = {"question": "xin chào"} | ({"user": user} if user is not None else {})
    assert client.post(PREFIX + "/answer", headers=HEADERS, json=payload).status_code == 200
    assert spy.requests[0].user.is_guest


def test_guest_never_gets_order_data_even_if_rag_leaks(monkeypatch):
    client = make_client(monkeypatch, LeakyOrderRAG())
    body = client.post(
        PREFIX + "/answer", headers=HEADERS, json={"question": "đơn #123 đâu?"}
    ).json()
    assert body["metadata"]["fallback"] == "LOGIN_REQUIRED" and body["sources"] == []
    assert "#123" not in body["answer"]


def test_logged_in_user_keeps_order_answer(monkeypatch):
    client = make_client(monkeypatch, LeakyOrderRAG())
    body = client.post(
        PREFIX + "/answer",
        headers=HEADERS,
        json={"question": "đơn #123 đâu?", "user": {"id": "u-1"}},
    ).json()
    assert body["sources"][0]["type"] == "ORDER" and "#123" in body["answer"]


@pytest.mark.parametrize(
    "payload",
    [
        {"question": ""},
        {"question": "   "},
        {},
        {"question": "ok", "history": [{"role": "system", "content": "x"}]},
        {"question": "ok", "history": [{"role": "user", "content": "x"}] * 41},
    ],
)
def test_invalid_payload_is_rejected(monkeypatch, payload):
    client = make_client(monkeypatch, SpyRAG())
    assert client.post(PREFIX + "/answer", headers=HEADERS, json=payload).status_code == 422


def test_question_longer_than_configured_limit_is_rejected(monkeypatch):
    client = make_client(monkeypatch, SpyRAG(), max_len=20)
    r = client.post(PREFIX + "/answer", headers=HEADERS, json={"question": "a" * 21})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_trace_is_json_serialisable_with_retrieved_chunks(monkeypatch):
    class TracedRAG(LeakyOrderRAG):
        async def invoke(self, request):
            trace = RAGTrace(model="m", retrieved=[RetrievedChunk("c1", "d1", 0.8, 0.9)])
            return RAGResult("ok", Intent.FAQ_POLICY, [], trace, None)

    body = (
        make_client(monkeypatch, TracedRAG())
        .post(PREFIX + "/answer", headers=HEADERS, json={"question": "x"})
        .json()
    )
    assert body["trace"]["retrieved"][0]["chunk_id"] == "c1"
    assert body["metadata"]["retrievalCount"] == 1


# ---------------- /stream ----------------
def test_stream_emits_tokens_sources_and_done(monkeypatch):
    client = make_client(monkeypatch, SpyRAG())
    r = client.post(
        PREFIX + "/stream", headers=HEADERS, json={"question": "Có được hủy đơn không?"}
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    assert events[-1][0] == "done"
    assert events[-1][1]["intent"] == "FAQ_POLICY" and "trace" in events[-1][1]
    assert all(name in {"token", "sources", "done"} for name, _ in events)


def test_stream_hides_order_sources_and_answer_from_guest(monkeypatch):
    client = make_client(monkeypatch, LeakyOrderRAG())
    events = parse_sse(
        client.post(PREFIX + "/stream", headers=HEADERS, json={"question": "đơn #123 đâu?"}).text
    )
    assert not [e for e in events if e[0] == "sources"]
    done = events[-1][1]
    assert events[-1][0] == "done" and done["metadata"]["fallback"] == "LOGIN_REQUIRED"


def test_stream_reports_engine_error_event(monkeypatch):
    events = parse_sse(
        make_client(monkeypatch, FailingStreamRAG())
        .post(PREFIX + "/stream", headers=HEADERS, json={"question": "x"})
        .text
    )
    assert events[0] == ("token", {"text": "Xin "})
    assert events[-1][0] == "error" and events[-1][1]["code"] == "GENERATION_ERROR"


def test_stream_does_not_leak_internal_exception_details(monkeypatch):
    text = (
        make_client(monkeypatch, CrashingRAG())
        .post(PREFIX + "/stream", headers=HEADERS, json={"question": "x"})
        .text
    )
    events = parse_sse(text)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "INTERNAL_ERROR"
    assert "chi tiết nội bộ" not in text
