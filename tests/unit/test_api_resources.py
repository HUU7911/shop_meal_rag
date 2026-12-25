from mb_01_api.app.db.models.chat import Conversation
from tests.unit.api_helpers import INTERNAL_KEY, build


def chat(ctx, text="Có được hủy đơn không?", conversation_id=None):
    body = {"message": text}
    if conversation_id:
        body["conversationId"] = conversation_id
    return ctx.client.post(ctx.url("/chat"), json=body).json()


# Với khách ẩn danh, conversation_id ngẫu nhiên đóng vai trò bí mật.
def test_history_is_returned_in_order(monkeypatch):
    ctx = build(monkeypatch)
    first = chat(ctx)
    cid = first["conversationId"]

    ok = ctx.client.get(ctx.url(f"/history/{cid}"))
    assert ok.status_code == 200
    body = ok.json()
    assert [m["role"] for m in body["messages"]] == ["user", "assistant"]
    assert body["messages"][1]["messageId"] == first["messageId"] and body["total"] == 2
    assert body["messages"][1]["sources"][0]["id"] == "cancellation_policy"
    assert ctx.client.get(ctx.url("/history/c_missing")).status_code == 404


def test_conversation_bound_to_a_user_is_not_accessible_anonymously(monkeypatch):
    ctx = build(monkeypatch)
    ctx.store.conversations["c_owned"] = Conversation(id="c_owned", user_id="alice", title=None)
    r = ctx.client.post(ctx.url("/chat"), json={"conversationId": "c_owned", "message": "hi"})
    assert r.status_code == 403
    assert ctx.client.get(ctx.url("/history/c_owned")).status_code == 403
    assert ctx.client.delete(ctx.url("/history/c_owned")).status_code == 403
    assert ctx.store.messages == []  # không có gì bị ghi thêm


def test_history_pagination_uses_camel_case_page_size(monkeypatch):
    ctx = build(monkeypatch)
    cid = chat(ctx)["conversationId"]
    chat(ctx, "Còn đổi địa chỉ?", conversation_id=cid)
    page = ctx.client.get(ctx.url(f"/history/{cid}?page=2&pageSize=2")).json()
    assert page["page"] == 2 and page["pageSize"] == 2 and page["total"] == 4
    assert [m["content"] for m in page["messages"]][0] == "Còn đổi địa chỉ?"


def test_delete_history_soft_deletes(monkeypatch):
    ctx = build(monkeypatch)
    cid = chat(ctx)["conversationId"]
    assert ctx.client.delete(ctx.url(f"/history/{cid}")).status_code == 204
    assert ctx.client.get(ctx.url(f"/history/{cid}")).status_code == 404
    assert ctx.store.conversations[cid].deleted_at is not None  # soft delete, dữ liệu còn


def test_create_conversation_is_anonymous_and_list_endpoint_is_gone(monkeypatch):
    ctx = build(monkeypatch)
    created = ctx.client.post(ctx.url("/conversations"))
    assert created.status_code == 201 and created.json()["conversationId"].startswith("c_")
    assert ctx.store.conversations[created.json()["conversationId"]].user_id is None
    assert (
        ctx.client.get(ctx.url("/conversations")).status_code == 405
    )  # không còn liệt kê theo user


def test_conversation_title_comes_from_first_question(monkeypatch):
    ctx = build(monkeypatch)
    cid = chat(ctx, "Có được hủy đơn không?")["conversationId"]
    chat(ctx, "Câu hỏi khác", conversation_id=cid)
    assert ctx.store.conversations[cid].title == "Có được hủy đơn không?"


# ---------- feedback ----------
def feedback(ctx, cid, mid, rating="NEGATIVE", reason="INACCURATE"):
    return ctx.client.post(
        ctx.url("/feedback"),
        json={
            "conversationId": cid,
            "messageId": mid,
            "rating": rating,
            "reason": reason,
            "comment": "Giá không đúng",
        },
    )


def test_feedback_only_for_assistant_messages_of_the_conversation(monkeypatch):
    ctx = build(monkeypatch)
    first = chat(ctx)
    cid, mid = first["conversationId"], first["messageId"]

    ok = feedback(ctx, cid, mid)
    assert (
        ok.status_code == 200
        and ok.json()["accepted"] is True
        and ok.json()["feedbackId"].startswith("f_")
    )
    assert feedback(ctx, cid, "m_missing").status_code == 404
    assert feedback(ctx, "c_other", mid).status_code == 404  # message không thuộc conversation đó
    user_msg = next(m for m in ctx.store.messages if m.role == "user")
    assert (
        feedback(ctx, cid, user_msg.id).status_code == 422
    )  # không đánh giá câu hỏi của chính mình


def test_resubmitting_feedback_updates_instead_of_duplicating(monkeypatch):
    ctx = build(monkeypatch)
    first = chat(ctx)
    cid, mid = first["conversationId"], first["messageId"]
    a = feedback(ctx, cid, mid).json()["feedbackId"]
    b = feedback(ctx, cid, mid, rating="POSITIVE", reason="OTHER").json()["feedbackId"]
    assert a == b and len(ctx.store.feedback) == 1
    assert (
        ctx.store.feedback[0].rating == "POSITIVE" and ctx.store.feedback[0].reason is None
    )  # reason chỉ cho NEGATIVE


def test_feedback_validates_enums_and_comment_length(monkeypatch):
    ctx = build(monkeypatch)
    first = chat(ctx)
    bad = ctx.client.post(
        ctx.url("/feedback"),
        json={
            "conversationId": first["conversationId"],
            "messageId": first["messageId"],
            "rating": "MEH",
        },
    )
    assert bad.status_code == 422
    long = ctx.client.post(
        ctx.url("/feedback"),
        json={
            "conversationId": first["conversationId"],
            "messageId": first["messageId"],
            "rating": "NEGATIVE",
            "comment": "x" * 1001,
        },
    )
    assert long.status_code == 422


# ---------- admin ----------
class StubIngestion:
    def __init__(self):
        self.modes = []

    async def start(self, mode):
        from mb_01_api.app.schemas.ingestion_schema import IngestionRunResponse

        self.modes.append(mode)
        return IngestionRunResponse(run_id=7, mode=mode, status="RUNNING")


def test_admin_endpoint_requires_internal_key(monkeypatch):
    stub = StubIngestion()
    ctx = build(monkeypatch, ingestion=stub)
    url = ctx.url("/admin/ingestion/run?mode=full")
    assert ctx.client.post(url).status_code == 403
    assert (
        ctx.client.post(url, headers={"Authorization": "Bearer eyJhbGciOi.payload.sig"}).status_code
        == 403
    )  # JWT không còn có tác dụng
    assert ctx.client.post(url, headers={"X-Internal-Key": "wrong"}).status_code == 403
    assert ctx.client.post(url, headers={"X-Internal-Key": ""}).status_code == 403
    assert stub.modes == []

    via_key = ctx.client.post(url, headers={"X-Internal-Key": INTERNAL_KEY})
    assert via_key.status_code == 202 and via_key.json() == {
        "runId": 7,
        "mode": "full",
        "status": "RUNNING",
        "startedAt": None,
        "finishedAt": None,
        "added": 0,
        "updated": 0,
        "deleted": 0,
        "skipped": 0,
        "error": None,
    }
    assert (
        ctx.client.post(
            ctx.url("/admin/ingestion/run?mode=drop"), headers={"X-Internal-Key": INTERNAL_KEY}
        ).status_code
        == 422
    )


# ---------- health ----------
class StubHealth:
    def __init__(self, status):
        self.status = status

    async def check_all(self):
        return {"status": self.status, "checks": {"mysql": "ok"}}


def test_liveness_is_always_ok_and_readiness_maps_status_to_http_code(monkeypatch):
    ctx = build(monkeypatch, health=StubHealth("unavailable"))
    assert ctx.client.get(ctx.url("/health")).json() == {"status": "ok"}
    assert ctx.client.get(ctx.url("/health/ready")).status_code == 503
    for status in ("ok", "degraded"):
        ctx = build(monkeypatch, health=StubHealth(status))
        assert ctx.client.get(ctx.url("/health/ready")).status_code == 200
