"""Run from project root. Requests use the configured LLM. No login or persistent chat."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
gold = ROOT/'mb_02_embedding/eval/golden_set.jsonl'
client = """
import json,sys,httpx,time
from mb_01_api.app.core.config import get_settings
s=get_settings()
with httpx.Client(timeout=100,trust_env=False,headers={'X-Internal-Key':s.internal_api_key.get_secret_value()}) as c:
    for row in json.load(sys.stdin):
        data={'question':row['question'],'history':row.get('history',[]),'user':{}}
        start=time.perf_counter()
        try:
            res=c.post('http://127.0.0.1:8000'+s.api_prefix+'/internal/rag/answer',json=data)
            res.raise_for_status()
            d=res.json()
            trace=d['trace']
            out=dict(intent=d['intent'],answer=d['answer'],fallback=d['metadata'].get('fallback'),
                sources=[{k:v for k,v in src.items() if k in ('id','type','title','documentId','productId','chunkId')} for src in d['sources']],
                docs=trace['retrieved'],usage=trace.get('usage'),times=trace.get('latency_ms'))
        except Exception as exc:
            out={'error':type(exc).__name__}
        print(json.dumps(dict(id=row['id'],ms=round((time.perf_counter()-start)*1000,2),**out)),flush=True)
"""
if __name__=='__main__':
    rows=[json.loads(x) for x in gold.read_text('utf8').splitlines()]
    out=Path(sys.argv[1])
    with out.open('x',encoding='utf8') as f:
        subprocess.run(['docker','compose','-p','ai3608qa','exec','-T','chatbot','python','-c',client],
                       input=json.dumps(rows).encode(),stdout=f,check=True,cwd=ROOT)
    result=[json.loads(x) for x in out.read_text('utf8').splitlines()]
    assert [r['id'] for r in rows]==[r['id'] for r in result]
    print('Responses',len(result),'errors',sum('error' in x for x in result))
