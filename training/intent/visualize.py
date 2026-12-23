"""Generate offline HTML and PNGs from the latest validation run."""
import csv
import json
import math
from functools import lru_cache
from html import escape

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits

from .features import cached_vectors, tfidf
from .train import LABELS, OUT, SEED, classifier, csvfile, load

NAVY, MUTED, TEAL, BLUE = "#122841", "#425976", "#007667", "#3456bd"
NAMES = {"Rules":"Bộ luật", "NB":"Naive Bayes", "Logistic":"Logistic Regression",
         "SVM":"Linear SVM", "Forest":"Random Forest", "KNN":"KNN + MiniLM"}
SHORT = ["Chính sách","Đơn hàng","Ngoài phạm vi","Chi tiết","Tìm món","Giao tiếp"]


@lru_cache
def font(size, bold=False):
    for family in (("arialbd.ttf","DejaVuSans-Bold.ttf") if bold else ("arial.ttf","DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            pass
    raise RuntimeError("Install Arial or DejaVu Sans")


def board(title, subtitle, height=710):
    img = Image.new("RGB", (1300,height), "#ffffff")
    d = ImageDraw.Draw(img)
    d.rectangle((0,0,12,height),fill=TEAL)
    d.text((54,32),"SHOP MEAL     /     INTENT CLASSIFICATION     ·     VALIDATION",
           fill=TEAL,font=font(18,True))
    d.text((52,67),title,fill=NAVY,font=font(36,True))
    d.text((54,121),subtitle,fill=MUTED,font=font(21))
    return img,d


def bar(d,x,y,width,value,color,label):
    d.rounded_rectangle((x,y,x+width,y+22),6,fill="#edf1f7")
    if value>0:
        d.rounded_rectangle((x,y,x+round(value*width),y+22),6,fill=color)
    d.text((x+width+12,y-1),label,font=font(20,True),fill=NAVY)


def paired(filename,title,note,items,left,right,fmt,log=False):
    img,d=board(title,note)
    for x,label,color in [(330,left,BLUE),(810,right,TEAL)]:
        d.text((x,177),label,font=font(21,True),fill=color)
    for i,(name,a,b) in enumerate(items):
        y=236+74*i
        d.text((52,y-1),name,font=font(21,True),fill=NAVY)
        for j,(x,v,c) in enumerate([(330,a,BLUE),(810,b,TEAL)]):
            if log:
                top=max(t[j+1] for t in items)
                length=math.log1p(v*100)/math.log1p(top*100)
            else:
                length=v
            bar(d,x,y,330,length,c,format(v,fmt) if v else "—")
    img.save(OUT/filename)


def confusion(name,cm):
    img,d=board(NAMES[name]+"  /  Ma trận nhầm lẫn",
                "Hàng là nhãn đúng, cột là dự đoán. Số trong ô là số câu. Màu thể hiện tỷ lệ theo hàng.",790)
    for i,row in enumerate(cm):
        d.text((52,254+i*84),SHORT[i],font=font(22,True),fill=NAVY)
        d.text((315+i*166,195),SHORT[i],anchor="mm",font=font(20,True),fill=NAVY)
        for j,n in enumerate(row):
            x,y=232+j*166,229+i*84
            prop=n/sum(row)
            target=(0,112,101) if i==j else (185,62,29)
            color=tuple(round(246-(246-v)*prop**.6) for v in target)
            d.rounded_rectangle((x,y,x+159,y+77),8,fill=color)
            d.text((x+79,y+39),str(n),anchor="mm",font=font(24,True),
                   fill="white" if prop>.50 else NAVY)
    img.save(OUT/f"confusion_{name}.png")


def curve(best):
    train,valid=[load(f"processed/{split}.jsonl") for split in ("train","validation")]
    x,z=([r["question"] for r in rows] for rows in (train,valid))
    y,truth=(np.array([r["expected_intent"] for r in rows]) for rows in (train,valid))
    points=[]
    if best=="KNN":
        full=cached_vectors(x)[0]
        val=cached_vectors(z)[0]
    for fraction in (.1,.25,.5,.75,1.):
        idx=np.arange(len(x))
        if fraction<1:
            idx,_=train_test_split(idx,train_size=fraction,stratify=y,random_state=SEED)
        if best=="KNN":
            a,b=full[idx],val
        else:
            vec=tfidf()
            a=vec.fit_transform([x[i] for i in idx])
            b=vec.transform(z)
        clf=classifier(best).fit(a,y[idx])
        points.append(dict(n=len(idx),train=f1_score(y[idx],clf.predict(a),average="macro"),
                           validation=f1_score(truth,clf.predict(b),average="macro")))
    csvfile("learning_curve.csv",points)
    img,d=board(NAMES[best]+"  /  Đường học",
                "Macro-F1 theo số câu huấn luyện. Mỗi mốc dùng một mẫu phân tầng và cùng tập validation.")
    low=max(0,math.floor(min(min(p["train"],p["validation"]) for p in points)*10)-1)
    for tick in range(low,11):
        sy=600-360*(tick-low)/(10-low)
        d.line((150,sy,1220,sy),fill="#dae1ec",width=2)
        d.text((128,sy),f"{tick*10}%",anchor="rm",font=font(19),fill=MUTED)
    for j,(label,c) in enumerate([("train",BLUE),("validation",TEAL)]):
        d.text((150+j*245,173),label.upper(),font=font(20,True),fill=c)
        coords=[(150+1050*p["n"]/len(x),600-360*(10*p[label]-low)/(10-low)) for p in points]
        d.line(coords,fill=c,width=4)
        for (px,py),p in zip(coords,points,strict=True):
            d.ellipse((px-6,py-6,px+6,py+6),fill=c)
            d.text((px,py+(-22 if j==0 else 24)),f"{p[label]:.2%}",font=font(18,True),anchor="mm",fill=c)
            if j==0:
                d.text((px,645),f"{p['n']:,}",anchor="mm",fill=NAVY,font=font(21))
    img.save(OUT/"learning_curve.png")
    return points


def main():
    run=json.loads((OUT/"metrics.json").read_text("utf8"))
    cm=json.loads((OUT/"confusion.json").read_text("utf8"))
    with (OUT/"per_class.csv").open(encoding="utf-8-sig") as f:
        per=list(csv.DictReader(f))
    best=run["best"]
    rows=sorted(run["metrics"], key=lambda m:-m["macro_f1"])
    assert LABELS==["FAQ_POLICY","ORDER_STATUS","OUT_OF_SCOPE","PRODUCT_DETAIL","PRODUCT_SEARCH","SMALLTALK"]
    paired("comparison.png","So sánh hiệu quả phân loại",
           f"{run['validation']:,} câu · 6 nhãn · Xếp theo Macro-F1 giảm dần",
           [(NAMES[r["name"]],r["accuracy"],r["macro_f1"]) for r in rows],
           "Accuracy","Macro-F1",".2%")
    paired("timing.png","Thời gian thực nghiệm",
           "Trục log(1 + 100t) riêng cho mỗi cột. MiniLM gồm khởi tạo encoder qua Docker. Bộ luật không cần huấn luyện.",
           [(NAMES[r["name"]],r["fit_s"],r["predict_ms"]) for r in rows],
           "Huấn luyện (giây)","Dự đoán theo lô (ms/câu)",".3f",True)
    paired("per_class.png",NAMES[best]+"  /  Kết quả từng nhãn",
           "Precision đo độ chính xác trong các dự đoán của nhãn. Recall đo tỷ lệ nhận diện các câu thực sự thuộc nhãn.",
           [(SHORT[i],float(t["precision"]),float(t["recall"]))
            for i,t in enumerate(r for r in per if r["model"]==best)],
           "Precision","Recall",".2%")
    for name,mat in cm.items():
        confusion(name,mat)
    points=curve(best)
    selected=next(r for r in rows if r["name"]==best)
    assert abs(points[-1]["validation"]-selected["macro_f1"])<1e-6
    wrong=run["validation"]-int(np.trace(cm[best]))
    n,i,j=max((n,i,j) for i,row in enumerate(cm[best]) for j,n in enumerate(row) if i!=j)
    print("Best",best,"errors",wrong,"top error",n,LABELS[i],LABELS[j])
    print("Learning curve",points)
    html="""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Shop Meal · So sánh mô hình</title>
    <style>body{font:17px/1.6 system-ui;color:#122841;background:#edf2f5;margin:3vw auto;padding:0 3vw;max-width:1100px}
    header,section,details{background:white;margin:16px 0;border-radius:12px;overflow:auto}
    header,section{padding:22px 30px}header{border-top:6px solid #007667}summary{cursor:pointer;padding:16px 24px;font-weight:600}
    h1,h2{line-height:1.2;margin:10px 0}b,small,a{color:#006958}a{display:inline-block;margin-right:14px}
    img{width:100%;display:block;border-radius:12px;margin:14px 0}table{width:100%;border-collapse:collapse;white-space:nowrap}
    td,th{border-bottom:1px solid #dae1ec;padding:9px;text-align:right}td:first-child,th:first-child{text-align:left}
    @media print{body{background:white}img,section{break-inside:avoid}}</style>"""
    html+=f"""<header><small>SHOP MEAL · THỰC NGHIỆM TRÊN VALIDATION</small>
    <h1>{NAMES[best]} đạt Macro-F1 {selected['macro_f1']:.2%}</h1>
    <p>Huấn luyện trên {run['train']} câu. Mô hình chọn theo Macro-F1 dự đoán sai {wrong}/{run['validation']:,} câu.
    Lỗi phổ biến nhất là nhận <b>{LABELS[i]}</b> thành <b>{LABELS[j]}</b> ({n} câu).</p>
    <p>Dữ liệu tổng hợp theo mẫu. Tập test được giữ riêng. Kết quả chưa đo chất lượng trên hội thoại thực tế.</p>
    <a href="errors.csv">Câu sai</a><a href="model_comparison.csv">So sánh CSV</a>
    <a href="per_class.csv">Chi tiết nhãn</a><a href="learning_curve.csv">Đường học</a>
    <a href="metrics.json">JSON</a></header><img src="comparison.png" alt="So sánh sáu phương pháp">
    <section><h2>Chỉ số validation</h2><table><tr><th>Phương pháp</th><th>Accuracy</th>
    <th>Precision</th><th>Recall</th><th>Macro-F1</th><th>Weighted-F1</th><th>MB</th></tr>"""
    for r in rows:
        html+="<tr><td>"+escape(NAMES[r["name"]])+"</td>"
        html+="".join(f"<td>{r[k]:.2%}</td>" for k in ("accuracy","precision","recall","macro_f1","weighted_f1"))
        html+="<td>"+(f"{r['size_mb']:.2f}" if r["size_mb"] else "—")+"</td></tr>"
    html+="""</table><p>Precision và Recall lấy trung bình đều giữa các nhãn. Dung lượng chỉ tính tệp joblib.
    KNN cần thêm MiniLM. Bộ luật dùng câu gốc cùng ID. Các mô hình học dùng câu đã xử lý.</p></section>
    <img src="per_class.png" alt="Precision và recall"><section><h2>Ma trận nhầm lẫn</h2>"""
    for r in rows:
        key=r["name"]
        html+=f'<details {"open" if key==best else ""}><summary>{NAMES[key]}</summary><img src="confusion_{key}.png" alt="Ma trận {key}"></details>'
    html+="""</section><img src="learning_curve.png" alt="Đường học"><img src="timing.png" alt="Thời gian">
    <section><h2>Cách đọc thời gian</h2><p>Mỗi hàng tính cả khâu tạo đặc trưng. Với MiniLM, số đo bao gồm tải mô hình cục bộ
    và truyền dữ liệu Docker cho từng tập. Mỗi lô được chia cho số câu để tính trung bình.
    Không dùng các số này làm độ trễ của một yêu cầu trực tiếp. Không tính thời gian lưu mô hình.</p></section></html>"""
    (OUT/"index.html").write_text(html,"utf8")


if __name__=="__main__":
    with threadpool_limits(limits=2):
        main()
