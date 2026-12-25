"""Run in image with repository mounted at /check (read-only)."""
import asyncio
import csv
import json
from pathlib import Path

from mb_02_embedding.app.rag.intent_router import IntentRouter
from mb_02_embedding.app.rag.query_processor import QueryProcessor
from mb_02_embedding.app.rag.guardrails import Guardrails
from mb_01_api.app.core.errors import GuardrailBlocked
from mb_02_embedding.app.rag.types import HistoryTurn


async def main():
    router = IntentRouter(enabled=True)
    assert router.model is not None
    base = Path("/check/training/intent")
    qp = QueryProcessor(None)
    guard = Guardrails()
    for split in ("test", "fresh", "golden"):
        if split == "golden":
            rows = [json.loads(s) for s in Path("/check/mb_02_embedding/eval/golden_set.jsonl").read_text().splitlines()]
        else:
            with (base / f"reports/v3/{split}_predictions.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            raw = {r["id"]:r["question"] for r in map(json.loads,(base/("test.jsonl" if split=="test" else "v3/fresh.jsonl")).read_text().splitlines())}
            p = router.model.probabilities([raw[r["id"]] for r in rows])
            assert all(router.model.labels[v.argmax()]==r["predicted"] and abs(float(r["confidence"])-v.max())<1e-5 for v,r in zip(p, rows,strict=True))
        wrong = []
        clarify = 0
        for r in rows:
            question = r["question"] if split=="golden" else raw[r["id"]]
            try:
                pq = await qp.process(guard.check_input(question),[HistoryTurn(h["role"],h["content"]) for h in r.get("history",[])])
                intent = router.route(pq.standalone,pq.filters)
            except GuardrailBlocked:
                intent = "OUT_OF_SCOPE"
            if intent is None:
                clarify += 1
            if intent != r.get("expected",r.get("expected_intent")):
                wrong.append((question,str(intent)))
        print(split,len(rows),len(rows)-len(wrong),clarify,wrong[:5] if split=="golden" else "")


if __name__ == "__main__":
    asyncio.run(main())
