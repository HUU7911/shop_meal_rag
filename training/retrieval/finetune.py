"""CPU fine-tuning of the final MiniLM transformer block with frozen lower layers."""
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F
from sentence_transformers import SentenceTransformer

from mb_02_embedding.app.embedding.text_normalizer import normalize_text

HERE = Path(__file__).resolve().parent
OUT = HERE / "runs" / "minilm-v1"
BASE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SEED = 3608


def read(name):
    return [json.loads(line) for line in (HERE/(name+".jsonl")).read_text("utf8").splitlines()]


def save(name, obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),"utf8")


def audit():
    docs = {d["chunk_id"]:d for d in read("corpus")}
    train = {r["id"]:r for r in read("train")}
    owned = {k for r in train.values() for k in r["expected_chunk_ids"]}
    triples = read("triplets")
    pairs = set()
    for t in triples:
        r = train[t["query_id"]]
        pos,neg = t["positive_chunk_id"],t["negative_chunk_id"]
        assert pos in r["expected_chunk_ids"] and neg in owned and neg not in r["expected_chunk_ids"]
        assert t["anchor"] == r["question"] and t["positive"] == docs[pos]["embed_text"]
        assert t["negative"] == docs[neg]["embed_text"] and t["positive"] != t["negative"]
        pairs.add((t["query_id"],pos,neg))
    assert len(pairs)==len(triples) and {t["query_id"] for t in triples}==set(train)
    assert len(docs)==199 and len(triples)==2568
    print("verified",len(triples),len(train),Counter(docs[t["positive_chunk_id"]]["content_type"] for t in triples))
    return docs,triples


def metrics(ranks, total):
    hits = np.array(ranks)
    out = {"MRR":1.0/ranks[0]}
    for k in (1,5,10):
        out[f"Recall@{k}"] = float((hits<=k).sum()/total)
        out[f"Hit@{k}"] = float(ranks[0]<=k)
        out[f"NDCG@{k}"] = sum(1/math.log2(i+1) for i in ranks if i<=k)/sum(
            1/math.log2(i+2) for i in range(min(total,k)))
    return out


def measure(model, docs, rows, detail=None):
    texts = [d["embed_text"] for d in docs.values()]+[r["question"] for r in rows]
    x = model.encode([normalize_text(s) for s in texts],batch_size=32,normalize_embeddings=True,
                     show_progress_bar=False)
    assert x.shape == (len(texts),384) and np.isfinite(x).all()
    scores = x[len(docs):] @ x[:len(docs)].T
    ids = list(docs)
    groups = {"all":[]}
    records = []
    loss = []
    for r,s in zip(rows,scores,strict=True):
        truth = set(r["expected_chunk_ids"])
        order = [ids[i] for i in np.argsort(-s,kind="stable")]
        ranks = sorted(order.index(i)+1 for i in truth)
        m = metrics(ranks,len(truth))
        groups["all"].append(m)
        groups.setdefault(docs[next(iter(truth))]["content_type"],[]).append(m)
        loss.append(float(np.logaddexp.reduce(20*s) - np.logaddexp.reduce(20*s[[ids.index(i) for i in truth]])))
        records.append(dict(id=r["id"],question=r["question"],rank=ranks[0],
                            top=docs[order[0]]["title"],expected=" | ".join(docs[k]["title"] for k in sorted(truth)),
                            top10=" ".join(order[:10]), **m))
    if detail:
        with (OUT/detail).open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    result={g:dict(n=len(ms),**{key:float(np.mean([m[key] for m in ms])) for key in ms[0]})
            for g,ms in groups.items()}
    result["loss"]=float(np.mean(loss))
    return result


def train():
    OUT.mkdir(exist_ok=True,parents=True)
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    rng = random.Random(SEED)
    docs,triples = audit()
    valid = read("validation")
    model = SentenceTransformer(BASE,device="cpu",local_files_only=True)
    base = measure(model,docs,valid,"validation_base.csv")
    print("baseline",base["all"])
    model.requires_grad_(False)
    block = model[0].auto_model.encoder.layer[-1]
    block.requires_grad_(True)
    print("trainable",sum(p.numel() for p in block.parameters()))
    opt = torch.optim.AdamW(block.parameters(),lr=2e-5,weight_decay=.01)
    history=[dict(epoch=0,validation=base)]
    best=-1
    checkpoint=OUT/"block.pt"
    for epoch in range(1,4):
        rng.shuffle(triples)
        model.eval()
        block.train()
        losses=[]
        for start in range(0,len(triples),32):
            batch=triples[start:start+32]
            texts=[normalize_text(t[k]) for k in ("anchor","positive","negative") for t in batch]
            unique=list(dict.fromkeys(texts))
            indices={q:i for i,q in enumerate(unique)}
            opt.zero_grad(set_to_none=True)
            embeddings=F.normalize(model(model.tokenize(unique))["sentence_embedding"],dim=1)
            a,p,n=embeddings[[indices[q] for q in texts]].chunk(3)
            loss=F.softplus(20*((a*n).sum(1)-(a*p).sum(1)+.05)).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(block.parameters(),1.0)
            opt.step()
            losses.extend([loss.item()]*len(batch))
            if start%640==0:
                print("training",epoch,start,round(float(np.mean(losses)),4))
        model.eval()
        val=measure(model,docs,valid)
        history.append(dict(epoch=epoch,train_loss=float(np.mean(losses)),validation=val))
        if val["all"]["NDCG@10"]>best:
            best=val["all"]["NDCG@10"]
            chosen=epoch
            torch.save(block.state_dict(),checkpoint)
        save("history.json",history)
        print("epoch",epoch,val["all"])
    block.load_state_dict(torch.load(checkpoint,map_location="cpu",weights_only=True))
    model.save_pretrained(str(OUT/"shop-minilm"),safe_serialization=True)
    del model,block,opt
    tuned=SentenceTransformer(str(OUT/"shop-minilm"),device="cpu",local_files_only=True)
    check=measure(tuned,docs,valid,"validation_tuned.csv")
    assert abs(check["all"]["NDCG@10"]-best)<1e-6
    save("selection.json",dict(epoch=chosen,criterion="validation NDCG@10",seed=SEED,base=BASE))
    test=read("test")
    original=SentenceTransformer(BASE,device="cpu",local_files_only=True)
    results=dict(epoch=chosen,validation=dict(base=base,tuned=check),
                 test=dict(base=measure(original,docs,test,"test_base.csv"),
                           tuned=measure(tuned,docs,test,"test_tuned.csv")))
    save("metrics.json",results)
    print("RESULT",json.dumps(results["test"]))


if __name__=="__main__":
    train()
