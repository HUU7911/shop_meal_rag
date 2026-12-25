import json

from mb_01_api.app.db.models.chat import Conversation
from mb_01_api.app.schemas.chat_schema import Intent, SourceItem, SourceType
from mb_01_api.app.services.mock_rag_engine import MockRAGEngine
from mb_02_embedding.app.rag.types import RAGEvent, RAGResult, RAGTrace
from tests.unit.api_helpers import build


class SpyRAG(MockRAGEngine):
    def __init__(self):
        super().__init__()
        self.requests = []

    async def invoke(self, request):
        self.requests.append(request)
        return await super().invoke(request)


class LeakyOrderRAG:
    """Mô phỏng RAGEngine bị lỗi: trả dữ liệu đơn hàng cho cả khách."""

    async def invoke(self, request):
        src = SourceItem(type=SourceType.ORDER, id="123", title="Đơn #123")
        return RAGResult(
            "Đơn #123 đang được giao", Intent.ORDER_STATUS, [src], RAGTrace(model="x"), None
        )

    async def stream(self, request):
        yield RAGEvent("done", await self.invoke(request))


class FailingStreamRAG:
    async def invoke(self, request):
        raise AssertionError("không dùng")

    async def stream(self, request):
        yield RAGEvent("token", "Xin ")
        yield RAGEvent("error", "LLM sập")


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_guest_can_chat_and_response_has_ids_sources_and_request_id(monkeypatch):
    ctx = build(monkeypatch)
    r = ctx.client.post(ctx.url("/chat"), json={"message": "Có được hủy đơn không?"})
    assert r.status_code == 200 and r.headers["X-Request-ID"]
    body = r.json()
    assert body["conversationId"].startswith("c_") and body["messageId"].startswith("m_")
    assert body["intent"] == "FAQ_POLICY" and body["sources"][0]["type"] == "POLICY"
    assert len(ctx.store.messages) == 2


def test_second_turn_reuses_conversation_and_sends_history_to_rag(monkeypatch):
    spy = SpyRAG()
    ctx = build(monkeypatch, rag_engine=spy)
    first = ctx.client.post(ctx.url("/chat"), json={"message": "Có được hủy đơn không?"}).json()
    ctx.client.post(
        ctx.url("/chat"),
        json={"conversationId": first["conversationId"], "message": "Còn đổi địa chỉ?"},
    )
    assert [t.role for t in spy.requests[1].history] == ["user", "assistant"]
    assert spy.requests[1].history[0].content == "Có được hủy đơn không?"
    assert len(ctx.store.conversations) == 1


def test_guest_asking_about_orders_is_told_to_log_in(monkeypatch):
    ctx = build(monkeypatch)
    body = ctx.client.post(ctx.url("/chat"), json={"message": "Đơn hàng #123 đang ở đâu?"}).json()
    assert body["intent"] == "ORDER_STATUS" and body["metadata"]["fallback"] == "LOGIN_REQUIRED"
    assert body["sources"] == []


def test_guest_never_receives_order_data_even_if_rag_leaks_it(monkeypatch):
    ctx = build(monkeypatch, rag_engine=LeakyOrderRAG())
    body = ctx.client.post(ctx.url("/chat"), json={"message": "đơn của tôi"}).json()
    assert "123" not in body["answer"] and body["sources"] == []
    assert body["metadata"]["fallback"] == "LOGIN_REQUIRED"


def test_public_chat_is_always_anonymous_and_never_forwards_a_token(monkeypatch):
    spy = SpyRAG()
    ctx = build(monkeypatch, rag_engine=spy)
    ctx.client.post(ctx.url("/chat"), json={"message": "Đơn hàng #123 đâu?"})
    ctx.client.post(
        ctx.url("/chat"),
        json={"message": "Đơn hàng #123 đâu?"},
        headers={"Authorization": "Bearer eyJhbGciOi.payload.sig", "X-User-Id": "admin"},
    )
    assert all(
        r.user.is_guest and r.user.token is None and r.user.roles == () for r in spy.requests
    )


def test_authorization_header_is_ignored_not_rejected(monkeypatch):
    ctx = build(monkeypatch)
    for header in ("Bearer not-a-jwt", "Basic abc", "garbage"):
        r = ctx.client.post(
            ctx.url("/chat"), json={"message": "hi"}, headers={"Authorization": header}
        )
        assert r.status_code == 200


def test_message_length_and_blank_are_validated_with_standard_error_body(monkeypatch):
    ctx = build(monkeypatch, max_len=50)
    too_long = ctx.client.post(ctx.url("/chat"), json={"message": "x" * 51})
    assert too_long.status_code == 422
    err = too_long.json()["error"]
    assert (
        err["code"] == "VALIDATION_ERROR" and err["requestId"] == too_long.headers["X-Request-ID"]
    )
    assert ctx.store.messages == []  # lượt không hợp lệ không được lưu
    assert ctx.client.post(ctx.url("/chat"), json={"message": "x" * 50}).status_code == 200
    assert ctx.client.post(ctx.url("/chat"), json={"message": "   "}).status_code == 422
    assert ctx.client.post(ctx.url("/chat"), json={}).status_code == 422
    assert len(ctx.store.messages) == 2  # chỉ lượt hợp lệ được lưu


def test_validation_error_does_not_echo_user_input(monkeypatch):
    ctx = build(monkeypatch, max_len=5)
    r = ctx.client.post(ctx.url("/chat"), json={"message": "số thẻ 4111111111111111"})
    assert "4111" not in r.text


def test_rate_limit_returns_429_with_retry_after(monkeypatch):
    ctx = build(monkeypatch, rate_limit=2)
    codes = [
        ctx.client.post(ctx.url("/chat"), json={"message": "hi"}).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]
    r = ctx.client.post(ctx.url("/chat"), json={"message": "hi"})
    assert r.json()["error"]["code"] == "RATE_LIMITED" and int(r.headers["Retry-After"]) > 0


def test_unknown_route_uses_standard_error_body(monkeypatch):
    ctx = build(monkeypatch)
    r = ctx.client.get(ctx.url("/nope"))
    assert (
        r.status_code == 404
        and r.json()["error"]["code"] == "NOT_FOUND"
        and r.json()["error"]["requestId"]
    )


def test_incoming_request_id_is_echoed_and_garbage_is_replaced(monkeypatch):
    ctx = build(monkeypatch)
    ok = ctx.client.get(ctx.url("/health"), headers={"X-Request-ID": "trace-123"})
    assert ok.headers["X-Request-ID"] == "trace-123"
    bad = ctx.client.get(ctx.url("/health"), headers={"X-Request-ID": "bad id\twith spaces!"})
    assert (
        bad.headers["X-Request-ID"] != "bad id\twith spaces!"
        and len(bad.headers["X-Request-ID"]) == 32
    )


def test_stream_emits_token_sources_done_and_persists_the_turn(monkeypatch):
    ctx = build(monkeypatch)
    r = ctx.client.post(ctx.url("/chat/stream"), json={"message": "Có được hủy đơn không?"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    names = [n for n, _ in events]
    assert names[0] == "token" and names[-2:] == ["sources", "done"]
    done = events[-1][1]
    assert done["messageId"].startswith("m_") and done["conversationId"].startswith("c_")
    streamed = "".join(d["text"] for n, d in events if n == "token").strip()
    assert streamed == done["answer"] and len(ctx.store.messages) == 2


def test_stream_failure_midway_emits_error_and_saves_nothing(monkeypatch):
    ctx = build(monkeypatch, rag_engine=FailingStreamRAG())
    r = ctx.client.post(ctx.url("/chat/stream"), json={"message": "hi"})
    events = parse_sse(r.text)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "GENERATION_ERROR"
    assert "done" not in [n for n, _ in events] and ctx.store.messages == []


def test_stream_pre_flight_errors_are_real_http_statuses(monkeypatch):
    ctx = build(monkeypatch)
    ctx.store.conversations["c_owned"] = Conversation(id="c_owned", user_id="someone", title=None)
    r = ctx.client.post(
        ctx.url("/chat/stream"), json={"conversationId": "c_owned", "message": "hi"}
    )
    assert r.status_code == 403  # conversation đã gắn với user thì khách không dùng được
    r = ctx.client.post(
        ctx.url("/chat/stream"), json={"conversationId": "c_missing", "message": "hi"}
    )
    assert r.status_code == 404
