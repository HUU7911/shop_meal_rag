"""Validate the committed dataset offline. Use --live for the running Docker stack."""
import json
import subprocess
import sys

from .build import HERE, SPLITS, corpus, norm, reserve


def read(name):
    return [json.loads(line) for line in (HERE / (name + ".jsonl")).read_text(
        encoding="utf8").splitlines()]


def check():
    docs, families = corpus()
    rows = read("corpus")
    assert len(rows) == len(docs) == len({r["chunk_id"] for r in rows})
    for r in rows:
        c = docs[r["chunk_id"]]
        assert all(getattr(c, key) == value for key, value in r.items())
    seen = reserve()
    owners, groups, queries = {}, {}, {}
    for split in SPLITS:
        questions = read(split)
        assert questions
        for r in questions:
            key = norm(r["question"])
            assert key and key not in seen and r["id"] not in queries
            seen.add(key)
            queries[r["id"]] = r
            assert groups.setdefault(r["group"], split) == split
            ids = r["expected_chunk_ids"]
            assert ids and [docs[i].document_id for i in ids] == r["expected_doc_ids"]
            if r["expected_intent"] == "PRODUCT_SEARCH":
                assert ids == families[r["group"]]
            for i in ids:
                assert owners.setdefault(docs[i].document_id, split) == split
    assert set(owners) == {d.document_id for d in docs.values()}
    triples = set()
    for t in read("triplets"):
        qid = t["query_id"]
        r = queries[qid]
        p, n = t["positive_chunk_id"], t["negative_chunk_id"]
        assert owners[docs[p].document_id] == owners[docs[n].document_id] == "train"
        assert p in r["expected_chunk_ids"] and n not in r["expected_chunk_ids"]
        assert t["positive"] == docs[p].embed_text != docs[n].embed_text == t["negative"]
        assert t["anchor"] == r["question"] and (qid, p, n) not in triples
        triples.add((qid, p, n))
    assert {q for q, _, _ in triples} == {r["id"] for r in read("train")}
    print(len(queries), "queries,", len(triples), "triplets OK")


def live():
    code = """
import httpx, os, json, sys, tempfile
from pathlib import Path
from mb_02_embedding.eval.run_eval import load_golden
data=json.load(sys.stdin)
with tempfile.TemporaryDirectory() as tmp:
    for name in ('train','validation','test'):
        path=Path(tmp)/(name+'.jsonl')
        path.write_text(chr(10).join(map(json.dumps,data[name])),encoding='utf8')
        assert len(load_golden(path, None))==len(data[name])
url=os.environ['QDRANT_URL']+'/collections/'+os.environ['QDRANT_COLLECTION']+'/points/scroll'
records={}
offset=None
while True:
    r=httpx.post(url,headers={'api-key':os.getenv('QDRANT_API_KEY','')},
        json={'limit':256,'offset':offset,'with_payload':True,'with_vector':False})
    r.raise_for_status()
    result=r.json()['result']
    records.update({row['id']:row['payload'] for row in result['points']})
    offset=result.get('next_page_offset')
    if offset is None:break
for c in data['corpus']:
    hit=records[c['chunk_id']]
    assert hit['enabled'] and all(hit[k]==c[k] for k in ('document_id','content_type','text')), c['document_id']
print('load_golden OK, Qdrant matches',len(data['corpus']),'chunks')
"""
    subprocess.run(
        ["docker", "compose", "-p", "ai3608qa", "exec", "-T", "chatbot", "python", "-c", code],
        input=json.dumps({k: read(k) for k in (*SPLITS, "corpus")}).encode(),
        check=True,
    )


if __name__ == "__main__":
    check()
    if "--live" in sys.argv:
        live()
