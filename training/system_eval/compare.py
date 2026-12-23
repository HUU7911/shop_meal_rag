"""Run from project root with the chatbot container running. Uses only temporary indexes."""
import subprocess, json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[2]
def rows(name):
    return [json.loads(x) for x in (root/name).read_text('utf8').splitlines()]
if __name__=='__main__':
    payload=dict(gold=rows('mb_02_embedding/eval/golden_set.jsonl'),docs=rows('training/retrieval/corpus.jsonl'))
    code="""
import torch,asyncio,json,sys
from mb_02_embedding.eval.run_eval import eval_intent,history_of,QueryProcessor,IntentRouter
from mb_01_api.app.core.config import get_settings
from mb_02_embedding.app.rag.factory import build_retrieval_stack
from mb_02_embedding.app.embedding.embedding_service import EmbeddingService
from qdrant_client import AsyncQdrantClient,models
from mb_02_embedding.app.rag.retriever import Retriever
from mb_02_embedding.app.rag.query_processor import semantic_query
torch.set_num_threads(4)
data=json.load(sys.stdin)
async def run():
 s=get_settings()
 assert IntentRouter(enabled=True).model is not None
 result={str(v):await eval_intent(data['gold'],s.model_copy(update={'intent_ml_enabled':v})) for v in (False,True)}
 client,base,ret,rr=await build_retrieval_stack(s)
 await ret.verify()
 assert rr.enabled
 await client.close()
 scores={}
 for key,model in [('base',base),('tuned',EmbeddingService('/tmp/shop-eval-minilm-v1',384,device='cpu',lexical=True))]:
    db=AsyncQdrantClient(':memory:')
    await db.create_collection('bench',vectors_config={'dense':models.VectorParams(size=384,distance=models.Distance.COSINE)},sparse_vectors_config={'sparse':models.SparseVectorParams()})
    vectors=model.embed_documents([r['embed_text'] for r in data['docs']])
    await db.upsert('bench',points=[models.PointStruct(id=r['chunk_id'],payload=dict(r,enabled=True),vector={'dense':v.dense,'sparse':models.SparseVector(indices=v.sparse_indices,values=v.sparse_values)}) for r,v in zip(data['docs'],vectors,strict=True)])
    ret=Retriever(db,model,collection='bench',hybrid_enabled=True,top_k=8)
    await ret.verify()
    if data.get('paired'):
        from mb_02_embedding.app.rag.factory import build_rag_engine
        from mb_01_api.app.integrations.product_source import create_product_client
        from mb_01_api.app.integrations.order_client import OrderClient
        from mb_02_embedding.app.rag.types import RAGRequest,RAGUser
        import mb_02_embedding.app.rag.factory as factory
        async def stack(settings): return db,model,ret,rr
        factory.build_retrieval_stack=stack
        engine,close=await build_rag_engine(s,create_product_client(s),OrderClient())
        result[key]=[]
        for r in data['gold']:
            if r['id'] not in data['paired']:continue
            res=await engine.invoke(RAGRequest(r['question'],history_of(r),RAGUser(user_id=None),r['id']))
            result[key].append(dict(id=r['id'],answer=res.answer,intent=res.intent.value,fallback=res.fallback_reason,docs=[x.document_id for x in res.trace.retrieved],times=res.trace.latency_ms))
        await close()
        continue
    for r in data['gold']:
        if not r.get('expected_doc_ids') or r['expected_intent']!='FAQ_POLICY':continue
        q=(await QueryProcessor(None).process(r['question'],history_of(r))).standalone
        for hybrid in (False,True):
            ret.hybrid_enabled=hybrid
            hits=await ret.search(q,content_types=['FAQ','POLICY','DOCUMENT'])
            assert hits[0].score_kind==('rrf' if hybrid else 'cosine')
            def record(tag,hs):
                result.setdefault(key+('-hybrid' if hybrid else '-dense')+tag,{})[r['id']]=[x.document_id for x in hs[:4]]
            record('',hits)
            missing=[x for x in hits if (q,x.chunk_id) not in scores]
            if missing:
                for x in rr.rerank(q,missing,len(missing)):scores[q,x.chunk_id]=x.rerank_score
            record('-bge',sorted(hits,key=lambda x:scores[q,x.chunk_id],reverse=True))
    await db.close()
 print(json.dumps(result))
asyncio.run(run())
"""
    import uuid
    if '--paired' in sys.argv:
        payload['paired']='q001 q008 q016 q024 q028 q052'.split()
    tmp='/tmp/shop-eval-minilm-'+uuid.uuid4().hex
    code=code.replace('/tmp/shop-eval-minilm-v1',tmp)
    docker=['docker','compose','-p','ai3608qa']
    subprocess.run(docker+['cp','training/retrieval/runs/minilm-v1/shop-minilm','chatbot:'+tmp],check=True,cwd=root)
    try:
        raw=subprocess.check_output(docker+['exec','-T','-e','HF_HUB_OFFLINE=1','-e','HF_HUB_DISABLE_PROGRESS_BARS=1','chatbot','python','-c',code],input=json.dumps(payload).encode(),cwd=root)
        d=json.loads(raw.splitlines()[-1])
        for k,v in d.items():
            if isinstance(v,list):
                print(k,[x['fallback'] for x in v])
                continue
            if 'accuracy_pct' in v: print(k,v['accuracy_pct'],[x['id'] for x in v['errors']]);continue
            truth={r['id']:set(r['expected_doc_ids']) for r in payload['gold']}
            print(k,len(v),sum(h[0] in truth[i] for i,h in v.items()),sum(bool(set(h)&truth[i]) for i,h in v.items()))
        Path(sys.argv[1]).write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
    finally:
        subprocess.run(docker+['exec','-T','-u','root','chatbot','python','-c',f"import shutil;shutil.rmtree('{tmp}')"],check=True,cwd=root)
