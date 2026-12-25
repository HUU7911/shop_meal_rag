"""Rebuild the static review from the recorded guest evaluation, without API calls."""
import json, math, statistics, hashlib
from pathlib import Path
from html import escape
from collections import Counter
root=Path(__file__).resolve().parents[2]
d=root/'docs/defense'
def read(path):
    return [json.loads(x) for x in path.read_text('utf8').splitlines()]
def load(path):
    return json.loads(path.read_text('utf8'))
gold=read(root/'mb_02_embedding/eval/golden_set.jsonl')
answers=read(d/'guest.jsonl')
catalog={x['product_id']:x for x in load(root/'data/products/food.json')}
kb={x['chunk_id']:x['text'] for x in read(root/'training/retrieval/corpus.jsonl')}
if hashlib.sha256((d/'guest.jsonl').read_bytes().replace(b'\r\n',b'\n')).hexdigest()!='d64ba75decdf85a75eb09139421d740429f63d43935b8d15f508b1a54f3b83bd':
    raise ValueError('Answers changed. Re-evaluate each answer before reusing annotations.')
assert len(gold)==60 and [x['id'] for x in gold]==[x['id'] for x in answers]
labels={
7:('Một phần','Đúng phương thức hoàn nhưng thiếu đơn vị ngày làm việc cho ATM và giờ làm việc cho ví.'),
9:('Một phần','Chỉ nêu SM-0404 hết hàng. Các phiên bản khác còn bán.'),
16:('Chưa đạt','Không tìm thấy nội dung dù FAQ đặt hàng có hướng dẫn.'),
19:('Một phần','Đồng nhất ví và thẻ với chuyển khoản. Nguồn chỉ nêu trường hợp đặc biệt khi thiếu tiền COD.'),
22:('Một phần','Khẳng định rộng về không hoàn tiền và bỏ qua trường hợp hủy hợp lệ.'),
28:('Chưa đạt','Chuyển từ gợi ý 45.000 đồng sang SM-0404 giá 37.000 đồng. Cần hỏi lại.'),
29:('Một phần','Từ chối thận trọng nhưng chưa giải đáp tình trạng cơm sườn nướng.'),
33:('Chưa đạt','Liệt kê cả SM-0390 đang ẩn, dù đã ghi tạm ngừng bán.'),
53:('Một phần','Thiếu điều kiện số lượng lớn cho nhóm đơn công ty.')}
gaps={7:'Đơn vị thời gian bị rút gọn.',19:'Không có căn cứ để coi thanh toán bằng thẻ là chuyển khoản.',22:'Nguồn quy định điều kiện từ chối nhận hàng không lý do chính đáng.',26:'Các đoạn được giữ không có mục 3 về hoàn tiền dù chính sách đầy đủ có mục này.',28:'Không có căn cứ chọn phần lớn từ lịch sử 45.000 đồng.',53:'Mở rộng phạm vi xuất hóa đơn cho doanh nghiệp.'}
comments={8:'Cả năm giá đều dưới 50.000 đồng và khớp danh mục.',10:'Không suy đoán dị ứng và có hướng dẫn hỏi cửa hàng.',24:'Đúng phương thức và mốc thời gian theo chính sách.',26:'Nêu được hoàn tiền có điều kiện. Cần bổ sung trích dẫn đúng mục.',30:'Đúng giá phần lớn của SM-0451 dù khác nhãn cũ. Nên trình bày khoảng giá.',31:'Đúng ngưỡng giá và có đánh dấu hết hàng.',35:'SM-0393 còn bán theo danh mục, trái với nhãn cũ.',51:'Từ chối hợp lý dù khác nhãn FAQ và mã NO_CONTEXT gốc.'}
rows=[]
for n,(r,x) in enumerate(zip(gold,answers,strict=True),1):
    verdict,why=labels.get(n,('Đạt',comments.get(n,'Đáp ứng ý chính hoặc xử lý đúng tình huống.')))
    evidence=[]
    for h in x['docs']:
        if h['chunk_id'] in kb:
            evidence.append(h['document_id']+' · '+kb[h['chunk_id']])
    for a in x['sources']:
        if a['id'] in catalog:
            p=catalog[a['id']]
            evidence.append(f"{a['id']} · {p['name']} · {p['price']:.0f} · {p['status']}")
    if n in gaps: assert x['sources']
    rows.append(dict(id=x['id'],grade=verdict,reason=why,gap=gaps.get(n),sources=len(x['sources']),evidence=evidence))
def latency(times):
    return dict(n=len(times),p50=statistics.median(times),p95=sorted(times)[math.ceil(.95*len(times))-1],sum=round(sum(times),2))
summary=dict(intent=sum(x['intent']==r['expected_intent'] for r,x in zip(gold,answers)),fallback=Counter(x['fallback'] or 'NONE' for x in answers),matching_fallback=sum(r.get('expected_fallback')==x['fallback'] for r,x in zip(gold,answers) if r.get('expected_fallback')),expected_fallback=sum('expected_fallback' in r for r in gold),grades=Counter(row['grade'] for row in rows),with_sources=sum(bool(x['sources']) for x in answers),gaps=len(gaps),turns=Counter(x['grade'] for x,r in zip(rows,gold) if r['history']),ms=latency([x['ms'] for x in answers]),steps={k:latency([x['times'][k] for x in answers if k in x['times']]) for k in ('retrieve','rerank','llm')})
if (d/'compare.json').exists():
    comp=load(d/'compare.json')
    truth={r['id']:set(r['expected_doc_ids']) for r in gold}
    summary['ablation']={k:[len(v),sum(h[0] in truth[i] for i,h in v.items()),sum(bool(set(h)&truth[i]) for i,h in v.items())] for k,v in comp.items() if k not in ('True','False')}
    summary['routing']={k:comp[k]['accuracy_pct'] for k in ['False','True']}
print(json.dumps(summary,ensure_ascii=False))
def save(file,obj):
    (d/file).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
save('summary.json',summary)
save('review.json',[{k:v for k,v in x.items() if k!='evidence'} for x in rows])
html="""<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Shop Meal · Đối chiếu 60 lượt</title>
<style>body{background:#f5f6f0;color:#183332;max-width:940px;margin:4vw auto;padding:0 18px;font:17px/1.55 Arial}h1{font-size:clamp(29px,5vw,48px);line-height:1.15}div{position:sticky;top:0;padding:15px 0;background:#f5f6f0}select,input{font:inherit;padding:8px;border:1px solid #557a73;border-radius:6px;max-width:55%}details{background:white;margin:10px 0;padding:17px;border-left:5px solid #19856e}details[data-bad="1"]{border-color:#c55526}summary{cursor:pointer;font-weight:bold}small{color:#50645a}pre{white-space:pre-wrap;font:inherit;overflow-wrap:anywhere}b{color:#883817}section{padding:10px 20px;background:#edf4ee}p{margin:10px 0}</style>
<h1>Shop Meal AI<br>Đối chiếu 60 lượt hỏi đáp</h1><p>Chọn câu để xem phản hồi gốc, lý do chấm và dữ liệu đối chiếu. Mỗi lượt có sẵn lịch sử nếu cần. Nhãn ban đầu được giữ để so sánh.</p>
<div><input id=q placeholder="Tìm câu hoặc mã món…" aria-label="Tìm kiếm"> <select id=f aria-label="Nhóm"><option>Tất cả</option><option>Đạt</option><option>Một phần</option><option>Chưa đạt</option><option>Thiếu căn cứ</option><option>Có lịch sử</option><option>Phản hồi dự phòng</option></select> <span id=count>60/60</span></div>"""
for x,r,m in zip(answers,gold,rows):
    tags=[m['grade']]
    if m['gap']:tags.append('Thiếu căn cứ')
    if r['history']:tags.append('Có lịch sử')
    if x['fallback']:tags.append('Phản hồi dự phòng')
    html+=f"""<details data-tag="{'|'.join(tags)}" data-bad="{int(m['grade']!='Đạt')}"><summary>{x['id']} · {escape(r['question'])}<br><small>{m['grade']} · {x['intent']} · {x['fallback'] or 'Trả lời'} · {x['ms']/1000:.2f} s</small></summary>"""
    for turn in r['history']:html+=f"<p>{turn['role']} · {escape(turn['content'])}</p>"
    html+=f"""<pre>{escape(x['answer'])}</pre><section><p>{m['reason']}</p><b>{m['gap'] or ''}</b><p>Nhãn gốc · {r['expected_intent']} · {r.get('expected_fallback','')} {escape(' / '.join(r['expected_answer_points']))}</p></section><p>Nguồn phản hồi · {', '.join(escape(a['id']) for a in x['sources']) or 'Không có'}</p>"""
    if m['evidence']:html+='<details><summary>Đối chiếu đoạn truy xuất và danh mục</summary><pre>'+escape('\n\n'.join(m['evidence']))+'</pre></details>'
    html+='</details>'
html+="""<script>function run(){let n=0;document.querySelectorAll('details[data-tag]').forEach(t=>{t.hidden=!(t.textContent.toLowerCase().includes(q.value.toLowerCase())&&(!f.selectedIndex||t.dataset.tag.split('|').includes(f.value)));if(!t.hidden)n++});document.querySelector('#count').textContent=n+'/60'}const q=document.querySelector('#q'),f=document.querySelector('#f');q.oninput=f.onchange=run</script></html>"""
(d/'index.html').write_text(html,'utf8')
