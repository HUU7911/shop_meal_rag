"""Offline comparison on ephemeral in-memory Qdrant indexes, before reranking."""
import json
from pathlib import Path

import numpy as np
import torch
from qdrant_client import QdrantClient, models
from transformers import AutoTokenizer
from mb_02_embedding.app.embedding.embedding_service import EmbeddingService
from mb_02_embedding.app.embedding.text_normalizer import normalize_text
from mb_02_embedding.app.rag.retriever import PREFETCH_LIMIT, build_filter
from finetune import BASE, OUT, metrics, read, save


def sparse(x):
    return models.SparseVector(indices=x.sparse_indices,values=x.sparse_values)


def verify_tokens(docs):
    texts = [normalize_text(r["embed_text"]) for r in docs]
    texts += [normalize_text(r["question"]) for s in ["train","validation","test"] for r in read(s)]
    original = AutoTokenizer.from_pretrained(BASE,local_files_only=True)
    loaded = AutoTokenizer.from_pretrained(str(OUT/"shop-minilm"),local_files_only=True)
    assert original(texts)["input_ids"] == loaded(texts)["input_ids"]
    print("Matching token IDs",len(texts),original.__class__.__name__, loaded.__class__.__name__)
    return len(texts)


def compare(path,docs):
    enc = EmbeddingService(path,384,device="cpu",lexical=True)
    assert enc.supports_sparse
    db = QdrantClient(":memory:")
    db.create_collection("compare",
        vectors_config={"dense":models.VectorParams(size=384,distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse":models.SparseVectorParams()})
    xs = enc.embed_documents([r["embed_text"] for r in docs])
    db.upsert("compare",points=[
        models.PointStruct(id=r["chunk_id"],vector={"dense":x.dense,"sparse":sparse(x)},
            payload=dict(enabled=True,content_type=r["content_type"]))
        for r,x in zip(docs,xs,strict=True)])
    result = {}
    for split in ("validation","test"):
        rows = read(split)
        groups={"all":[]}
        for row in rows:
            x=enc.embed_query(row["question"])
            is_product=row["expected_intent"].startswith("PRODUCT_")
            group="product" if is_product else "knowledge"
            flt=build_filter(["PRODUCT"] if is_product else ["FAQ","POLICY","DOCUMENT"])
            hits=db.query_points("compare",prefetch=[
                models.Prefetch(query=x.dense,using="dense",limit=PREFETCH_LIMIT,filter=flt),
                models.Prefetch(query=sparse(x),using="sparse",limit=PREFETCH_LIMIT,filter=flt)],
                query=models.FusionQuery(fusion=models.Fusion.RRF),limit=10).points
            assert len(hits)==10
            truth=set(row["expected_chunk_ids"])
            ranks=[i for i,p in enumerate(hits,1) if p.id in truth]
            m=metrics(ranks or [1000],len(truth))
            del m["MRR"]
            m["MRR@10"]=1/ranks[0] if ranks else 0
            m["Hit@8"]=float(any(i<=8 for i in ranks))
            groups["all"].append(m)
            groups.setdefault(group,[]).append(m)
        result[split]={k:dict(n=len(ms),**{key:float(np.mean([r[key] for r in ms])) for key in ms[0]}) for k,ms in groups.items()}
        print(split,result[split]["all"])
    db.close()
    return result


if __name__=="__main__":
    torch.set_num_threads(4)
    docs=read("corpus")
    n=verify_tokens(docs)
    data={"tokens_checked":n,"prefetch":PREFETCH_LIMIT,"base":compare(BASE,docs),
          "tuned":compare(str(OUT/"shop-minilm"),docs)}
    save("hybrid.json",data)
