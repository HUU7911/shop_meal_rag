"""Select abstention threshold on validation and report the fixed policy on regression data."""
import csv
import json
from collections import Counter
from html import escape

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, f1_score, log_loss

from ..features import HERE
from ..preprocessing import preprocess
from .dataset import BASE, MODEL, REPORT, read
from .route import decide


def write(name, rows):
    with (REPORT/name).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def stats(truth,pred):
    return {"accuracy":float(accuracy_score(truth,pred)),
            "f1":float(f1_score(truth,pred,average="macro")),
            "errors":int(sum(pred!=truth))}


def policy(truth,pred,conf,t):
    mask=conf>=t
    return dict(threshold=float(t),accepted=int(mask.sum()),clarify=int((~mask).sum()),
                coverage=float(mask.mean()),wrong=int(sum(mask & (truth!=pred))),
                accuracy=float(np.mean(truth[mask]==pred[mask])) if mask.any() else 0.0)


def main():
    old=joblib.load(HERE/"models/best_model.joblib")
    new=joblib.load(MODEL)
    source={r["id"]:r for r in read(HERE/"validation.jsonl")}
    train=read(BASE/"train.jsonl")
    valid=read(HERE/"processed/validation.jsonl")
    ids={r["id"] for r in train+valid}
    with (HERE/"reports/review.csv").open(encoding="utf-8-sig") as f:
        review=[r for r in csv.DictReader(f) if r["id"] in ids]
    write("review.csv",sorted(review,key=lambda r:"bất thường" not in r["flags"]))
    trials=json.loads((REPORT/"cv.json").read_text("utf8"))
    result={"train":len(train),"review":len(review),"selected":trials[0]}
    html="""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Shop Meal · Intent V3</title><style>body{font:17px/1.6 system-ui;color:#143149;background:#eff5f6;margin:3vw auto;max-width:1040px;padding:0 3vw}
    section{padding:22px 28px;background:white;margin:16px 0;border-radius:14px;overflow:auto}
    p{max-width:86ch}h1,h2{line-height:1.25}b,a,small{color:#006d60}table{border-collapse:collapse;width:100%}
    td,th{padding:9px;border-bottom:1px solid #d4e3e9;text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left}
    meter{width:140px}a{margin-right:16px}</style><small>SHOP MEAL / PHÂN LOẠI Ý ĐỊNH</small>
    <h1>Kiểm tra mô hình V3</h1><p>6.000 câu bổ sung từ 120 mẫu và 200 câu hỏi tổng tiền theo số thứ tự món. Bộ 300 câu đã dùng để phân tích lỗi, chỉ dùng để kiểm tra hồi quy. Xem kết quả test trong final.json.</p>"""
    errors=[]
    for split,rows,title in (("validation",valid,"Validation"),("challenge",read(HERE/"challenge.jsonl"),"Kiểm tra hồi quy")):
        texts=[preprocess(r["question"]) for r in rows]
        y=np.array([r["expected_intent"] for r in rows])
        before=old.predict(texts)
        probs=new.predict_proba(texts)
        pred=new.classes_[probs.argmax(axis=1)]
        conf=probs.max(axis=1)
        if split=="validation":
            grid=[policy(y,pred,conf,i/100) for i in range(50,100)]
            write("thresholds.csv",grid)
            eligible=[r for r in grid if r["accuracy"]>=.97 and r["coverage"]>=.5]
            pick=eligible[0] if eligible else max(grid,key=lambda r:r["accuracy"]*r["coverage"]**.1)
            t=pick["threshold"]
            result["threshold"]=t
        decision=policy(y,pred,conf,t)
        out={"old":stats(y,before),"new":stats(y,pred),"policy":decision,
             "log_loss":float(log_loss(y,probs,labels=new.classes_)),
             "per_class":classification_report(y,pred,output_dict=True,zero_division=0)}
        result[split]=out
        print(split,out["old"],out["new"],decision,flush=True)
        print("Recall",{k:round(out["per_class"][k]["recall"],3) for k in new.classes_})
        html+=f'<section><h2>{title} · {len(y)} câu</h2><table><tr><th>Phiên bản</th><th>Accuracy</th><th>Macro-F1</th><th>Sai</th></tr>'
        for key,label in [("old","SVM cũ"),("new","V3 đã hiệu chỉnh")]:
            m=out[key]
            html+=f"""<tr><td>{label}</td><td>{m['accuracy']:.2%}</td><td><meter value="{m['f1']}"></meter> {m['f1']:.2%}</td><td>{m['errors']}</td></tr>"""
        html+=f"""</table><p>Với ngưỡng <b>{t:.0%}</b>, tự phân loại {decision['accepted']} câu ({decision['coverage']:.2%}), hỏi lại {decision['clarify']} câu. Trong nhóm tự phân loại có {decision['wrong']} lỗi, độ chính xác {decision['accuracy']:.2%}.</p>
        <details><summary>Chi tiết từng nhãn trước khi hỏi lại</summary><table><tr><th>Nhãn</th><th>Precision</th><th>Recall</th><th>F1</th></tr>"""
        for k in new.classes_:
            a=out["per_class"][k]
            html+=f"""<tr><td>{k}</td><td>{a['precision']:.2%}</td><td>{a['recall']:.2%}</td><td>{a['f1-score']:.2%}</td></tr>"""
        html+="</table></details></section>"
        for i,r in enumerate(rows):
            item=source.get(r["id"],r)
            action=decide(item["question"],pred[i],conf[i],t)["action"]
            if before[i]!=y[i] or pred[i]!=y[i] or action=="clarify":
                errors.append(dict(split=split,id=r["id"],question=item["question"],expected=y[i],
                    old=before[i],new=pred[i],confidence=float(conf[i]),action=action,
                    template=item.get("template","")))
    write("errors.csv",errors)
    counts=Counter((r["template"],r["expected"],r["old"]) for r in errors
                   if r["split"]=="validation" and r["expected"]!=r["old"])
    html+="<section><h2>Lỗi validation theo mẫu cũ</h2><table><tr><th>Mẫu câu</th><th>Sai trước</th><th>Sai sau</th></tr>"
    for (pattern,label,guess),n in counts.most_common():
        remaining=sum(r["template"]==pattern and r["new"]!=r["expected"] for r in errors)
        html+=f"<tr><td>{escape(pattern)}</td><td>{n}</td><td>{remaining}</td></tr>"
    html+="""</table><p>Bảng trên chỉ gồm các mẫu từng có lỗi. Xem CSV để kiểm tra cả lỗi mới.</p>
    <a href="errors.csv">Lỗi và câu hỏi lại</a><a href="review.csv">Câu cần duyệt</a><a href="thresholds.csv">Các ngưỡng</a><a href="metrics.json">Số liệu</a></section>
    <section><h2>5 fold theo mẫu câu</h2><p>Chọn theo Macro-F1 trung bình trước hiệu chỉnh. Mỗi fold học TF-IDF riêng. Xác suất được hiệu chỉnh sigmoid từ dự đoán ngoài fold.</p>
    <table><tr><th>Cấu hình</th><th>Trung bình</th><th>Độ lệch chuẩn</th><th>5 fold</th></tr>"""
    for r in trials:
        scores=" · ".join(f"{v:.1%}" for v in r["scores"])
        html+=f"""<tr><td>{r['profile']} / {r['model']}</td><td>{r['mean']:.2%}</td><td>{r['std']:.2%}</td><td>{scores}</td></tr>"""
    html+='</table><a href="cv.json">Tham số chi tiết</a></section></html>'
    (REPORT/"index.html").write_text(html,"utf8")
    (REPORT/"metrics.json").write_text(json.dumps(result,indent=2),"utf8")


if __name__=="__main__":
    main()
