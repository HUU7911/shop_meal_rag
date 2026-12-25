"""Frozen evaluation and portable export. Run from repository root."""
import gzip
import json
import hashlib

import joblib
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from PIL import Image, ImageDraw

from mb_02_embedding.app.rag.intent_ml import ARTIFACT, Model
from ..preprocessing import fingerprint, preprocess
from ..visualize import font, SHORT
from .dataset import BASE, HERE, MODEL, REPORT, read
from .evaluate import policy, write


def export(model):
    cal, = model.calibrated_classifiers_
    features, svm = cal.estimator.steps[0][1], cal.estimator.steps[1][1]
    parts = []
    for _, v in features.transformer_list:
        if v.preprocessor is not None or not v.sublinear_tf:
            raise ValueError("Unsupported TF-IDF")
        parts.append(dict(analyzer=v.analyzer, pattern=v.token_pattern, range=v.ngram_range,
                          vocab={k:int(i) for k,i in v.vocabulary_.items()},idf=v.idf_.tolist()))
    data = dict(labels=model.classes_.tolist(), parts=parts, weights=svm.coef_.tolist(),
                bias=svm.intercept_.tolist(),sigmoid=[[float(c.a_),float(c.b_)] for c in cal.calibrators],
                threshold=json.loads((REPORT/"metrics.json").read_text("utf8"))["threshold"])
    temp=ARTIFACT.with_suffix(".tmp")
    temp.write_bytes(gzip.compress(json.dumps(data).encode(),mtime=0))
    runtime=Model(temp)
    sample=[r["question"] for r in read(HERE/"processed/validation.jsonl")]
    np.testing.assert_allclose(runtime.probabilities(sample),model.predict_proba(sample),atol=1e-6)
    temp.replace(ARTIFACT)
    return runtime


def chart(split, cm, report):
    im=Image.new("RGB",(1280,700),"white")
    d=ImageDraw.Draw(im)
    d.text((42,30),"SHOP MEAL   /   V3   ·   "+split.upper(),font=font(23,True),fill="#006858")
    d.text((42,80),f"Accuracy {report['accuracy']:.2%}       Macro-F1 {report['macro avg']['f1-score']:.2%}",font=font(34,True),fill="#152f48")
    d.text((42,145),"Hàng là nhãn đúng, cột là dự đoán trước khi hỏi lại. Đơn vị tính theo số câu.",font=font(22),fill="#385474")
    for i,row in enumerate(cm):
        d.text((45,270+70*i),SHORT[i],fill="#152f48",font=font(20,True))
        d.text((301+166*i,211),SHORT[i],anchor="mm",fill="#152f48",font=font(19,True))
        for j,n in enumerate(row):
            x,y=221+166*j,250+70*i
            d.rectangle((x,y,x+160,y+64),fill="#006858" if i==j else "#ffdfce" if n else "#edf2f6")
            d.text((x+80,y+32),str(n),anchor="mm",font=font(22,True),fill="white" if i==j else "#152f48")
    im.save(REPORT/(split+".png"))


def main():
    model=joblib.load(MODEL)
    runtime=export(model)
    fresh=read(BASE/"fresh.jsonl")
    seen={fingerprint(preprocess(r["question"])) for p in [BASE/"train.jsonl", *[HERE/(s+".jsonl") for s in ("train","test","validation","challenge")]] for r in read(p)}
    for r in fresh:
        key=fingerprint(preprocess(r["question"]))
        assert key not in seen, key
        seen.add(key)
    result=dict(sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),labels=runtime.labels)
    assert runtime.labels==sorted(set(r["expected_intent"] for r in fresh))
    for split,rows in [("test",read(HERE/"processed/test.jsonl")),("fresh",fresh)]:
        texts=[preprocess(r["question"]) for r in rows]
        truth=np.array([r["expected_intent"] for r in rows])
        p=model.predict_proba(texts)
        portable=runtime.probabilities(texts)
        np.testing.assert_allclose(p,portable,atol=1e-6)
        assert np.array_equal(p.argmax(1),portable.argmax(1))
        pred=model.classes_[p.argmax(1)]
        rep=classification_report(truth,pred,output_dict=True,zero_division=0)
        mat=confusion_matrix(truth,pred,labels=model.classes_)
        pol=policy(truth,pred,p.max(1),runtime.threshold)
        result[split]=dict(report=rep,matrix=mat.tolist(),policy=pol,max_delta=float(abs(p-portable).max()))
        print(split,len(rows),mat.trace(),rep["accuracy"],rep["macro avg"],pol,mat.tolist())
        write(split+"_predictions.csv",[dict(id=r["id"],question=r["question"],expected=truth[i],
            predicted=pred[i],confidence=float(p[i].max()),clarify=bool(p[i].max()<runtime.threshold)) for i,r in enumerate(rows)])
        chart(split,mat,rep)
    (REPORT/"final.json").write_text(json.dumps(result,indent=2),"utf8")


if __name__=="__main__":
    main()
