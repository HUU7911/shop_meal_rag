"""Verify the saved rankings independently, then render the comparison."""
import csv
import json
import math
from html import escape
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
OUT = ROOT/"runs/minilm-v1"


def load(name):
    return json.loads((OUT/(name+".json")).read_text("utf8"))


def rankings(split, version):
    with (OUT/f"{split}_{version}.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    queries = [json.loads(line) for line in (ROOT/(split+".jsonl")).read_text("utf8").splitlines()]
    for row, q in zip(rows, queries, strict=True):
        assert row["id"] == q["id"]
        ids = row["top10"].split()
        assert len(set(ids)) == 10
        truth = set(q["expected_chunk_ids"])
        pos = [i+1 for i,k in enumerate(ids) if k in truth]
        assert (pos[0] if pos else 11) == min(int(row["rank"]),11)
        for k in (1,5,10):
            assert abs(len(truth.intersection(ids[:k]))/len(truth)-float(row[f"Recall@{k}"])) < 1e-8
        dcg = sum(1/math.log2(i+1) for i in pos)
        ideal = sum(1/math.log2(i+2) for i in range(min(10,len(truth))))
        assert abs(dcg/ideal-float(row["NDCG@10"])) < 1e-8
    return rows


def main():
    data = load("metrics")
    history = load("history")
    assert data["epoch"] == max(history[1:],key=lambda r:r["validation"]["all"]["NDCG@10"])["epoch"]
    html = """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shop Meal · So sánh MiniLM</title><style>
body{font:17px/1.6 system-ui;background:#eff4f7;color:#152e44;max-width:1060px;margin:auto;padding:3vw}
section{background:white;padding:1.5em;margin:1em 0;border-radius:14px;overflow:auto}h1,h2{line-height:1.2}
table{border-collapse:collapse;width:100%}td,th{padding:9px;text-align:right;border-bottom:1px solid #dae4eb}
td:first-child,th:first-child{text-align:left}a,b,.gain{color:#00695b}.drop{color:#ae3a22}
meter{width:9em}a{margin-right:1em}summary{cursor:pointer}p{max-width:88ch}</style>
<b>SHOP MEAL / TRUY XUẤT NGỮ NGHĨA</b><h1>MiniLM trước và sau tinh chỉnh</h1>
<p>So sánh cosine trên 199 đoạn, không lọc theo ý định, không ghép từ khóa hoặc xếp hạng lại. Truy vấn tổng hợp, chia theo họ món và tài liệu. Nhãn FAQ và chính sách có thể thiếu nguồn liên quan.</p>"""
    html += f"""<section><h2>Chọn epoch {data['epoch']} bằng NDCG@10 trên validation</h2>
    <p>2.568 bộ ba từ 1.150 câu. Chỉ cập nhật tầng Transformer cuối. AdamW, LR 0,00002, batch 32, seed 3608. Loss train đo chênh lệch với mẫu âm, loss validation đo xác suất của tập đoạn đúng trên toàn kho. Hai thang đo khác nhau.</p>
    <table><tr><th>Epoch</th><th>Train loss</th><th>Validation loss</th><th>NDCG@10</th></tr>"""
    for h in history:
        v=h["validation"]
        print(h["epoch"],h.get("train_loss"),v["loss"],v["all"]["NDCG@10"])
        html += f"""<tr><td>{h['epoch'] or 'Gốc'}</td><td>{round(h['train_loss'],5) if h['epoch'] else '—'}</td><td>{v['loss']:.5f}</td><td>{v['all']['NDCG@10']:.4f}</td></tr>"""
    html += "</table></section>"
    for split in ("test","validation"):
        a,b = [rankings(split,m) for m in ("base","tuned")]
        old,new = data[split]["base"],data[split]["tuned"]
        html+=f"<section><h2>{split.title()} · {len(a)} câu</h2><table><tr><th>Chỉ số</th><th>Gốc</th><th>Tinh chỉnh</th><th>Chênh lệch</th></tr>"
        for key in ("Recall@1","Recall@5","Recall@10","Hit@1","Hit@5","Hit@10","MRR","NDCG@5","NDCG@10"):
            x,y = old["all"][key],new["all"][key]
            for table,val in ((a,x),(b,y)):
                assert abs(mean(float(t[key]) for t in table)-val)<1e-8
            html+=f"""<tr><td>{key}</td><td><meter value="{x}"></meter> {x:.4f}</td><td><meter value="{y}"></meter> {y:.4f}</td><td class="{'gain' if y>=x else 'drop'}">{y-x:+.4f}</td></tr>"""
        html+="</table><p>Recall tính tỷ lệ đoạn đúng tìm được cho từng câu rồi lấy trung bình. Hit tính tỷ lệ câu có ít nhất một đoạn đúng. MRR xét thứ hạng đầu tiên đúng trên cả 199 đoạn.</p>"
        html+="<table><tr><th>Nhóm</th><th>Số câu</th><th>NDCG@10 gốc</th><th>NDCG@10 mới</th><th>Hit@5 gốc</th><th>Hit@5 mới</th></tr>"
        for group in ("PRODUCT","FAQ","POLICY"):
            x,y=old[group],new[group]
            print(split,group,x["n"],x["NDCG@10"],y["NDCG@10"],x["Hit@5"],y["Hit@5"])
            html+=f"""<tr><td>{group}</td><td>{x['n']}</td><td>{x['NDCG@10']:.4f}</td><td>{y['NDCG@10']:.4f}</td><td>{x['Hit@5']:.2%}</td><td>{y['Hit@5']:.2%}</td></tr>"""
        delta = sorted([(int(t["rank"])-int(s["rank"]),s["question"],s["rank"],t["rank"]) for s,t in zip(a,b)])
        up=sum(d<0 for d,*_ in delta)
        down=sum(d>0 for d,*_ in delta)
        print(split,up,down,len(delta)-up-down)
        html+=f"""</table><p>Đoạn đúng đầu tiên tăng hạng ở {up} câu, giảm ở {down} câu và giữ hạng ở {len(delta)-up-down} câu.</p><details><summary>Các câu giảm hạng</summary><table><tr><th>Câu hỏi</th><th>Gốc</th><th>Mới</th></tr>"""
        for d,q,x,y in reversed(delta):
            if d>0:
                html+=f"<tr><td>{escape(q)}</td><td>{x}</td><td>{y}</td></tr>"
        html+=f"""</table></details><p><a href="{split}_base.csv">CSV gốc</a><a href="{split}_tuned.csv">CSV tinh chỉnh</a></p></section>"""
    if (OUT/"hybrid.json").exists():
        hybrid=load("hybrid")
        html+='<section><h2>Kiểm tra thêm với Qdrant trong bộ nhớ</h2><p>Cho trước nhóm tài liệu đúng. Kết hợp vector và từ khóa qua RRF, lấy 20 ứng viên mỗi nhánh. Dùng câu hỏi gốc, chưa xếp hạng lại hoặc sinh câu trả lời. Hit@8 đo tỷ lệ câu có ít nhất một đoạn đúng trong 8 kết quả đầu.</p><table><tr><th>Tập</th><th>Nhóm</th><th>Hit@8 gốc</th><th>Hit@8 mới</th><th>NDCG@10 gốc</th><th>NDCG@10 mới</th></tr>'
        for split in ("validation","test"):
            for g,title in (("all","Tất cả"),("product","Món ăn"),("knowledge","FAQ và chính sách")):
                u,v=[hybrid[m][split][g] for m in ("base","tuned")]
                html+=f"""<tr><td>{split}</td><td>{title}</td><td>{u['Hit@8']:.2%}</td><td>{v['Hit@8']:.2%}</td><td>{u['NDCG@10']:.4f}</td><td>{v['NDCG@10']:.4f}</td></tr>"""
        html+=f"""</table><p>Đã so sánh ID token của {hybrid['tokens_checked']} văn bản giữa mô hình gốc và checkpoint.</p><a href="hybrid.json">Số liệu truy xuất kết hợp</a></section>"""
    (OUT/"index.html").write_text(html+'<a href="metrics.json">Số liệu đầy đủ</a><a href="history.json">Lịch sử học</a></html>',"utf8")


if __name__=="__main__":
    main()
