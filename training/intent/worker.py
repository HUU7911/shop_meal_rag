"""Run inside the project's chatbot container with synthetic text on stdin."""
import asyncio
import json
import sys
from time import perf_counter


async def baseline(questions):
    from mb_01_api.app.core.errors import GuardrailBlocked
    from mb_02_embedding.app.rag.guardrails import Guardrails
    from mb_02_embedding.app.rag.intent_router import IntentRouter
    from mb_02_embedding.app.rag.query_processor import QueryProcessor

    guard, processor, router = Guardrails(), QueryProcessor(None), IntentRouter()
    labels = []
    start = perf_counter()
    for q in questions:
        try:
            pq = await processor.process(guard.check_input(q), [])
            labels.append(router.route(pq.standalone, pq.filters).value)
        except GuardrailBlocked:
            labels.append("OUT_OF_SCOPE")
    return labels, perf_counter() - start


def main():
    payload = json.load(sys.stdin)
    if "raw" in payload:
        print(json.dumps(asyncio.run(baseline(payload["raw"]))))
        return
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(4)
    model = SentenceTransformer(payload["model"], device="cpu", local_files_only=True)
    questions = payload["questions"]
    result = []
    for i in range(0, len(questions), 1024):
        result.append(model.encode(questions[i:i+1024], batch_size=64,
                                   normalize_embeddings=True, show_progress_bar=False))
        print("MiniLM", min(i+1024,len(questions)), "/", len(questions), file=sys.stderr, flush=True)
    sys.stdout.buffer.write(np.vstack(result).astype("<f4").tobytes())


if __name__ == "__main__":
    main()
