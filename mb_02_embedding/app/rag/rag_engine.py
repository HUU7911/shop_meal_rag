"""Điều phối pipeline RAG. Triển khai `RAGEngine` (xem rag/types.py).

guardrails(in) -> query_processor -> intent_router
    FAQ_POLICY     -> retriever -> rerank -> ngưỡng điểm
    PRODUCT_*      -> retriever(PRODUCT) -> tool product_* (giá/trạng thái LIVE)
    ORDER_STATUS   -> tool order_status (cần đăng nhập)
    SMALLTALK / OUT_OF_SCOPE -> trả lời có sẵn, KHÔNG gọi LLM
-> context_builder -> (không có context -> fallback, KHÔNG gọi LLM)
-> prompt_builder -> llm -> guardrails(out) -> RAGResult

Mọi thay đổi chất lượng phải kèm kết quả `make eval`.
"""

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from mb_01_api.app.core.errors import (
    EmbeddingError,
    GenerationError,
    GuardrailBlocked,
    RetrievalError,
    UpstreamUnavailableError,
    VectorDatabaseError,
)
from mb_01_api.app.schemas.chat_schema import Intent, SourceItem
from mb_02_embedding.app.rag import messages as msg
from mb_02_embedding.app.rag.allergy import allergy_answer
from mb_02_embedding.app.rag.answer_generator import TemplateAnswerGenerator, asks_ingredients
from mb_02_embedding.app.rag.context_builder import BuiltContext
from mb_02_embedding.app.rag.faq_match import exact_faq
from mb_02_embedding.app.rag.query_processor import (
    _extract_numbered_items,
    menu_budget,
    semantic_query,
    to_vnd,
    total_indices,
)
from mb_02_embedding.app.rag.tools.budget_plan import budget_plan_answer, parse_budget_plan
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.dessert_search import dessert_answer, wants_dessert
from mb_02_embedding.app.rag.tools.health_advice import health_answer, health_request
from mb_02_embedding.app.rag.tools.meal_plan import meal_plan_answer, parse_plan
from mb_02_embedding.app.rag.tools.nutrition_search import nutrition_answer, parse_need
from mb_02_embedding.app.rag.tools.order_status import order_status
from mb_02_embedding.app.rag.tools.product_detail import (
    product_detail,
    resolve_detail,
    resolve_retrieved_detail,
)
from mb_02_embedding.app.rag.tools.product_search import available_menu_search, product_search
from mb_02_embedding.app.rag.types import (
    Hit,
    RAGEvent,
    RAGRequest,
    RAGResult,
    RAGTrace,
    RetrievedChunk,
    TokenUsage,
    ToolResult,
)
from mb_02_embedding.app.rag.utils import apply_score_threshold, strip_accents, timed

log = logging.getLogger("app.rag.engine")
_RETRIEVAL_ERRORS = (EmbeddingError, VectorDatabaseError, RetrievalError)
KNOWLEDGE_TYPES = ["FAQ", "POLICY", "DOCUMENT"]


@dataclass
class _Prepared:
    """Kết quả bước chuẩn bị: hoặc đã có `result` (không cần LLM) hoặc có `messages` để gọi LLM."""

    trace: RAGTrace
    intent: Intent
    started: float
    result: RAGResult | None = None
    messages: list[dict] = field(default_factory=list)
    built: BuiltContext = field(default_factory=BuiltContext)
    question: str = ""


class DefaultRAGEngine:
    def __init__(
            self,
            *,
            settings,
            retriever,
            reranker,
            query_processor,
            router,
            guardrails,
            context_builder,
            prompt_builder,
            llm,
            product_client,
            order_client,
            answer_generator=None,
    ):
        """llm=None  => chế độ KHÔNG dùng LLM: câu trả lời do `answer_generator` (trích xuất +
        mẫu câu) tạo ra."""
        self.s = settings
        self.retriever, self.reranker, self.qp, self.router = (
            retriever,
            reranker,
            query_processor,
            router,
        )
        self.guardrails, self.context_builder, self.prompt_builder = (
            guardrails,
            context_builder,
            prompt_builder,
        )
        self.llm, self.product_client, self.order_client = llm, product_client, order_client
        self.answer_generator = answer_generator or TemplateAnswerGenerator(
            settings.support_contact
        )

    # ================= API =================
    async def invoke(self, request: RAGRequest) -> RAGResult:
        prep = await self._prepare(request)
        if prep.result is not None:
            return prep.result
        try:
            with timed(prep.trace, "llm"):
                answer, usage = await self.llm.generate(
                    prep.messages, max_tokens=self.s.llm_max_output_tokens
                )
        except GenerationError:
            log.warning("LLM lỗi", exc_info=True)
            return self._done(prep, msg.llm_unavailable(self.s.support_contact), "LLM_UNAVAILABLE")
        return self._finalize(prep, answer, usage)

    async def stream(self, request: RAGRequest) -> AsyncIterator[RAGEvent]:
        prep = await self._prepare(request)
        if prep.result is not None:
            yield RAGEvent("token", prep.result.answer)
            yield RAGEvent("sources", prep.result.sources)
            yield RAGEvent("done", prep.result)
            return
        parts: list[str] = []
        usage: dict = {}
        started = time.perf_counter()
        try:
            async for chunk in self.llm.stream(
                    prep.messages, max_tokens=self.s.llm_max_output_tokens
            ):
                if chunk.text:
                    parts.append(chunk.text)
                    yield RAGEvent("token", chunk.text)
                if chunk.usage:
                    usage = chunk.usage
        except GenerationError:
            log.warning("LLM stream lỗi", exc_info=True)
            if parts:  # đã phát một phần: báo lỗi, không thể rút lại
                yield RAGEvent("error", msg.llm_unavailable(self.s.support_contact))
                return
            result = self._done(
                prep, msg.llm_unavailable(self.s.support_contact), "LLM_UNAVAILABLE"
            )
            yield RAGEvent("token", result.answer)
            yield RAGEvent("sources", result.sources)
            yield RAGEvent("done", result)
            return
        prep.trace.latency_ms["llm"] = int((time.perf_counter() - started) * 1000)
        final = self._finalize(prep, "".join(parts), usage)
        yield RAGEvent("sources", final.sources)
        yield RAGEvent("done", final)  # client ưu tiên final.answer (guardrail có thể đã thay)

    # ================= chuẩn bị (dùng chung cho invoke/stream) =================
    async def _prepare(self, request: RAGRequest) -> _Prepared:
        trace = RAGTrace(
            model=getattr(self.llm, "model_name", None) if self.llm else "template-extractive",
            prompt_version=self.prompt_builder.version if self.llm else "extractive-v1",
        )
        prep = _Prepared(
            trace=trace,
            intent=Intent.FAQ_POLICY,
            started=time.perf_counter(),
            question=request.question,
        )
        contact = self.s.support_contact

        try:
            question = self.guardrails.check_input(request.question)
        except GuardrailBlocked:
            prep.intent = Intent.OUT_OF_SCOPE
            prep.result = self._done(prep, msg.BLOCKED, "BLOCKED")
            return prep
        prep.question = question

        # Đứng trước mọi công cụ gợi ý món: triệu chứng nguy hiểm và bệnh đã khai phải thắng.
        health = health_request(question, request.history)
        if health and health.urgent:
            prep.intent = Intent.PRODUCT_DETAIL
            prep.result = self._done(prep, health.urgent, None)
            return prep

        notice = allergy_answer(question, request.history, contact)
        if notice:
            prep.intent = Intent.PRODUCT_DETAIL
            prep.result = self._done(prep, notice, None)
            return prep

        if health:
            prep.intent = Intent.PRODUCT_SEARCH
            answer = allergy_answer(question, request.history, contact, product_turn=True)
            if not answer:
                try:
                    trace.tools_called.append("health_advice")
                    answer = await health_answer(self.product_client, health)
                except UpstreamUnavailableError:
                    prep.result = self._done(prep, msg.upstream_down(contact), "UPSTREAM_DOWN")
                    return prep
            prep.result = self._done(prep, answer, None)
            return prep

        plain_question = " ".join(strip_accents(question).split())
        if (re.search(r"\bnau\b", plain_question)
                and re.search(r"\b(?:bua (?:an|com)|mam com)\b", plain_question)
                and re.search(r"\b\d+(?:[.,]\d+)?\s*(?:k|nghin|ngan|dong)\b", plain_question)):
            prep.intent = Intent.PRODUCT_SEARCH
            prep.result = self._done(
                prep,
                "Mình có thể gợi ý các món bán sẵn trong thực đơn, nhưng chưa có giá nguyên liệu "
                "để tính chi phí nấu ăn. Bạn muốn mình gợi ý bữa ăn từ các món bán sẵn không?",
                "CLARIFY",
            )
            return prep

        if re.fullmatch(
            r"(?:co |quan co |shop co )?(?:nhung )?mon (?:gi|nao) khong cay(?: khong)?[?.! ]*",
            plain_question,
        ):
            prep.intent = Intent.PRODUCT_SEARCH
            prep.result = self._done(
                prep,
                "Mình chưa có thông tin đủ chắc chắn để xác nhận món nào hoàn toàn không cay. "
                "Bạn vui lòng hỏi cửa hàng về thành phần và ghi chú không cay khi đặt món nhé.",
                "CLARIFY",
            )
            return prep

        plan = parse_plan(question, request.history)
        money = None if plan else parse_budget_plan(question, request.history)
        sweet = not (plan or money) and wants_dessert(question)
        need = parse_need(question)
        if plan or money or sweet or need:
            prep.intent = Intent.PRODUCT_SEARCH
            answer = allergy_answer(question, request.history, contact, product_turn=True)
            if not answer:
                try:
                    if plan:
                        trace.tools_called.append("meal_plan")
                        answer = await meal_plan_answer(
                            self.product_client, question, request.history
                        )
                    elif money:
                        trace.tools_called.append("budget_plan")
                        answer = await budget_plan_answer(
                            self.product_client, question, request.history
                        )
                    elif sweet and not need:
                        trace.tools_called.append("dessert_search")
                        answer = await dessert_answer(self.product_client, question)
                    else:
                        trace.tools_called.append("nutrition_search")
                        # "đồ ngọt ít calo": lọc dinh dưỡng nhưng chỉ trong món tráng miệng
                        asked = f"{question} tráng miệng" if sweet else question
                        answer = await nutrition_answer(self.product_client, asked)
                except UpstreamUnavailableError:
                    prep.result = self._done(prep, msg.upstream_down(contact), "UPSTREAM_DOWN")
                    return prep
            prep.result = self._done(prep, answer, None)
            return prep

        if indices := total_indices(question, request.history):
            prep.intent = Intent.PRODUCT_DETAIL
            notice = allergy_answer(question, request.history, contact, product_turn=True)
            if notice:
                prep.result = self._done(prep, notice, None)
                return prep
            trace.standalone_question = question
            with timed(trace, "tools"):
                prep.result = await self._menu_total(prep, request.history, indices)
            return prep

        with timed(trace, "rewrite"):
            pq = await self.qp.process(question, request.history)
        trace.standalone_question, trace.filters = pq.standalone, pq.filters
        if pq.missing_selection:
            prep.result = self._done(
                prep,
                "Mình chưa xác định được món theo số bạn chọn. "
                "Bạn cho mình tên món hoặc xem lại danh sách nhé.",
                "CLARIFY",
            )
            return prep
        menu_lookup = pq.menu_listing or pq.budget_dish is not None
        maximum = pq.filters.get("max_price")

        with timed(trace, "route"):
            intent = (
                Intent.PRODUCT_SEARCH
                if menu_lookup
                else self.router.route(pq.standalone, pq.filters)
            )
            if pq.selected_name or pq.product_reference:
                intent = Intent.PRODUCT_DETAIL
        if intent is None:
            prep.result = self._done(
                prep,
                "Bạn muốn tìm món, hỏi chi tiết món, tra đơn hay hỏi chính sách của quán?",
                "CLARIFY",
            )
            return prep
        prep.intent = intent

        if intent in (Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL):
            notice = allergy_answer(question, request.history, contact, product_turn=True)
            if notice:
                prep.result = self._done(prep, notice, None)
                return prep

        if intent is Intent.SMALLTALK:
            prep.result = self._done(prep, msg.smalltalk(question), None)
            return prep
        if intent is Intent.OUT_OF_SCOPE:
            prep.result = self._done(prep, msg.OUT_OF_SCOPE, "OUT_OF_SCOPE")
            return prep
        if intent is Intent.ORDER_STATUS and (request.user.is_guest or not request.user.token):
            prep.result = self._done(prep, msg.LOGIN_REQUIRED, "LOGIN_REQUIRED")
            return prep

        if (
                self.llm is None
                and intent in (Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL)
                and asks_ingredients(question)
        ):
            # Hỏi thành phần/dị ứng: không có dữ liệu để khẳng định. Không dùng ngưỡng truy
            # xuất để quyết định, vì mô tả
            # món không chứa câu trả lời nên điểm rerank thấp (đo thực tế: 0.016) -> chuyển
            # thẳng cho cửa hàng.
            # Chỉ xét câu hỏi HIỆN TẠI (không xét câu nối tiếp) để câu "món này giá bao nhiêu?"
            # sau đó không bị từ chối nhầm.
            prep.result = self._done(prep, msg.ingredient_unknown(contact), None)
            return prep

        hits: list[Hit] = []
        tool_results: list[ToolResult] = []
        retrieval_failed = False

        if menu_lookup:
            with timed(trace, "tools"):
                trace.tools_called.append("product_search")
                try:
                    tool_results = await available_menu_search(
                        self.product_client, dish=pq.budget_dish or "", maximum=maximum
                    )
                except UpstreamUnavailableError:
                    prep.result = self._done(prep, msg.upstream_down(contact), "UPSTREAM_DOWN")
                    return prep
            if not tool_results:
                answer = (
                    "Mình chưa tìm thấy món nào đang còn hàng trong thực đơn."
                    if maximum is None
                    else f"Mình chưa tìm thấy món phù hợp còn hàng với {format_price(maximum)}. "
                         "Bạn muốn thử món khác hoặc đổi mức giá không?"
                )
                prep.result = self._done(prep, answer, "NO_CONTEXT")
                return prep
        elif intent is Intent.FAQ_POLICY:
            hits, retrieval_failed = await self._retrieve(pq, KNOWLEDGE_TYPES, trace)
        elif intent in (Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL):
            if intent is Intent.PRODUCT_DETAIL:
                # Tra theo tên trước để tránh chạy BGE khi danh mục đã xác định được món.
                with timed(trace, "tools"):
                    trace.tools_called.append("product_detail")
                    try:
                        product_id, clarification = await resolve_detail(
                            self.product_client, pq, request.history
                        )
                    except UpstreamUnavailableError:
                        prep.result = self._done(prep, msg.upstream_down(contact), "UPSTREAM_DOWN")
                        return prep
                if not product_id and not clarification:
                    hits, retrieval_failed = await self._retrieve(pq, ["PRODUCT"], trace)
                    product_id, clarification = resolve_retrieved_detail(pq, request.history, hits)
                if clarification:
                    prep.result = self._done(prep, clarification, "CLARIFY")
                    return prep
                if product_id:
                    with timed(trace, "tools"):
                        tool_results = [await product_detail(self.product_client, product_id)]
            else:
                hits, retrieval_failed = await self._retrieve(pq, ["PRODUCT"], trace)
                with timed(trace, "tools"):
                    trace.tools_called.append("product_search")
                    tool_results = await product_search(
                        self.product_client,
                        product_ids=list(dict.fromkeys(h.product_id for h in hits)),
                        filters=pq.filters,
                        keyword=semantic_query(pq.standalone),
                        size=5,
                    )
            live_ids = {t.ref_id for t in tool_results if t.ok and t.found}
            hits = [
                h for h in hits if h.product_id in live_ids
            ]  # mô tả chỉ cho sản phẩm còn xác minh được
        elif intent is Intent.ORDER_STATUS:
            with timed(trace, "tools"):
                trace.tools_called.append("order_status")
                tool_results = await order_status(
                    self.order_client, pq.filters.get("order_id"), user_token=request.user.token
                )

        built = self.context_builder.build(hits, tool_results, self.s.context_max_tokens)
        prep.built = built
        if not built.has_context:
            tools_down = tool_results and all(not t.ok for t in tool_results)
            if retrieval_failed or tools_down:
                prep.result = self._done(prep, msg.upstream_down(contact), "UPSTREAM_DOWN")
            elif (
                    tool_results
            ):  # tool chạy ổn nhưng không có dữ liệu (vd. không thấy đơn): nói thẳng
                prep.result = self._done(prep, tool_results[0].text, "NO_CONTEXT")
            else:
                prep.result = self._done(prep, msg.no_info(contact), "NO_CONTEXT")
            return prep

        if menu_lookup:
            # Giá và tên hiển thị phải khớp dữ liệu đã lọc, kể cả khi bật Gemini.
            heading = ("Một số đồ uống đang còn hàng trong thực đơn Shop Meal:"
                       if pq.budget_dish == "do uong"
                       else "Một số món đang còn hàng trong thực đơn Shop Meal:")
            if maximum is not None:
                # "dưới 50k" được lọc bằng 49.999 nên hiển thị lại là "dưới 50.000đ".
                label = (
                    f"dưới {format_price(maximum + 1)}"
                    if maximum % 1000 == 999
                    else format_price(maximum)
                )
                heading = f"Với mức giá {label}, bạn có thể chọn các món sau (đều còn hàng)."
            lines = [heading, ""]
            for index, item in enumerate(tool_results, 1):
                lines.append(f"{index}. **{item.title}** — {format_price(item.data['price'])}")
            lines.extend(["", "Giá món chưa bao gồm phí giao hàng."])
            prep.result = self._finalize(prep, "\n".join(lines), {})
            return prep

        if self.llm is None:  # chế độ không LLM: trích xuất + mẫu câu
            with timed(trace, "generate"):
                answer = self.answer_generator.generate(
                    intent=intent, question=question, hits=hits, tool_results=tool_results
                )
            if pq.carried_over:  # Nêu cách hiểu để khách sửa nếu muốn đổi chủ đề.
                answer = msg.followup_note(pq.carried_over) + answer
            prep.result = self._finalize(prep, answer, {})
            return prep

        prep.messages = self.prompt_builder.build(
            question=question,
            standalone=pq.standalone,
            history=request.history,
            context=built.text,
            intent=intent,
        )
        return prep

    async def _menu_total(self, prep, history, indices: list[int]) -> RAGResult:
        items = _extract_numbered_items(history)
        if any(i not in items for i in indices) or len(set(indices)) != len(indices):
            return self._done(
                prep,
                "Bạn gửi lại tên món hoặc chọn các số khác nhau trong danh sách vừa rồi nhé.",
                "CLARIFY",
            )
        prep.trace.tools_called.append("product_detail")
        results = []
        for i in indices:
            name = items[i]
            try:
                rows, _ = await self.product_client.search(keyword=name, size=20)
            except UpstreamUnavailableError:
                return self._done(prep, msg.upstream_down(self.s.support_contact), "UPSTREAM_DOWN")
            matches = [p for p in rows if strip_accents(p.name) == strip_accents(name)]
            if len(matches) != 1:
                return self._done(
                    prep,
                    f"Mình chưa xác định được món số {i}. Bạn gửi tên đầy đủ nhé.",
                    "CLARIFY",
                )
            item = await product_detail(self.product_client, matches[0].product_id)
            if not item.ok:
                return self._done(prep, msg.upstream_down(self.s.support_contact), "UPSTREAM_DOWN")
            if (
                    not item.found
                    or item.data["status"] not in {"AVAILABLE", "IN_STOCK", "ACTIVE"}
                    or not item.data["price"] > 0
                    or strip_accents(item.title) != strip_accents(name)
            ):
                return self._done(
                    prep,
                    f"Món số {i} hiện chưa thể tính tiền. Bạn chọn món khác nhé.",
                    "CLARIFY",
                )
            results.append(item)
        prep.built = self.context_builder.build([], results, self.s.context_max_tokens)
        total = sum(item.data["price"] for item in results)
        lines = [f"Mỗi món một phần, tổng tiền là **{format_price(total)}**.", ""]
        for i, item in zip(indices, results, strict=True):
            lines.append(f"- Món {i} · {item.title} — {format_price(item.data['price'])}")
        if len(history) >= 2 and history[-2].role == "user" and history[-1].role == "assistant":
            budget = menu_budget(history[-2].content)
            if budget:
                limit = to_vnd(budget["number"], budget["unit"])
                if total > limit:
                    lines.append(
                        f"\nVượt ngân sách {format_price(limit)} "
                        f"của bạn **{format_price(total - limit)}**."
                    )
                elif total < limit:
                    lines.append(f"\nBạn còn lại {format_price(limit - total)}.")
                else:
                    lines.append("\nVừa đủ ngân sách của bạn.")
        lines.append("\nTổng tiền chưa bao gồm phí giao hàng.")
        return self._finalize(prep, "\n".join(lines), {})

    # ================= các bước con =================
    async def _retrieve(
            self, pq, content_types: list[str], trace: RAGTrace
    ) -> tuple[list[Hit], bool]:
        is_product = content_types == ["PRODUCT"]
        filters = (
            pq.filters if is_product else {k: v for k, v in pq.filters.items() if k != "category"}
        )  # danh mục MÓN không áp cho FAQ/Policy
        query = (
            semantic_query(pq.standalone) if is_product else pq.standalone
        )  # bỏ điều kiện giá/từ đệm
        try:
            with timed(trace, "retrieve"):  # gồm cả thời gian embed câu hỏi
                hits = await self.retriever.search(
                    query,
                    content_types=content_types,
                    filters=filters,
                    top_k=self.s.retrieval_top_k,
                )
        except _RETRIEVAL_ERRORS:
            log.warning("Truy xuất lỗi", exc_info=True)
            return [], True
        # A unique full FAQ match needs neither a model score nor an inferred cutoff.
        match = exact_faq(query, hits) if self.reranker.enabled and not is_product else None
        if match is not None:
            trace.retrieved.append(
                RetrievedChunk(match.chunk_id, match.document_id, match.score, None)
            )
            return [match], False
        if hits and self.reranker.enabled:
            limit = getattr(self.s, "rerank_candidates", 0)  # 0 = không giới hạn
            with timed(trace, "rerank"):
                hits = await asyncio.to_thread(
                    self.reranker.rerank,
                    query,
                    hits[:limit] if limit else hits,
                    self.s.rerank_top_n,
                )
        else:
            hits = hits[: self.s.rerank_top_n]
        hits, dropped = self._apply_threshold(hits)
        trace.retrieved.extend(
            RetrievedChunk(h.chunk_id, h.document_id, h.score, h.rerank_score) for h in hits
        )
        trace.dropped.extend(
            RetrievedChunk(h.chunk_id, h.document_id, h.score, h.rerank_score) for h in dropped
        )
        return hits, False

    def _apply_threshold(self, hits: list[Hit]) -> tuple[list[Hit], list[Hit]]:
        """Ngưỡng PHẢI được hiệu chỉnh bằng `make eval` (RETRIEVAL_SCORE_THRESHOLD). Chi tiết:
        utils.apply_score_threshold."""
        return apply_score_threshold(
            hits, self.s.retrieval_score_threshold, drop_unscored_rrf=self.llm is None
        )

    # ================= kết quả =================
    def _done(self, prep: _Prepared, answer: str, fallback: str | None) -> RAGResult:
        prep.trace.latency_ms["total"] = int((time.perf_counter() - prep.started) * 1000)
        return RAGResult(
            answer=answer,
            intent=prep.intent,
            sources=prep.built.sources if fallback is None and prep.built.has_context else [],
            trace=prep.trace,
            fallback_reason=fallback,
        )

    def _finalize(self, prep: _Prepared, answer: str, usage: dict) -> RAGResult:
        prep.trace.usage = TokenUsage(
            usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        )
        checked = self.guardrails.check_output(
            answer, context_text=prep.built.text, question=prep.question
        )
        prep.trace.latency_ms["total"] = int((time.perf_counter() - prep.started) * 1000)
        sources: list[SourceItem] = [] if checked.fallback_reason else prep.built.sources
        return RAGResult(
            answer=checked.answer,
            intent=prep.intent,
            sources=sources,
            trace=prep.trace,
            fallback_reason=checked.fallback_reason,
        )
