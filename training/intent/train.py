"""Validation experiment. Does not read the test set or change production routing."""
import csv
import json
import shutil
from time import perf_counter

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.naive_bayes import MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from .features import HERE, MODEL, cached_vectors, tfidf, worker
from .preprocessing import fingerprint, preprocess

OUT = HERE / "reports" / "validation"
MODELS = HERE / "models"
LABELS = sorted(json.loads((HERE/"patterns.json").read_text("utf8")))
SEED = 3608


def load(split):
    return [json.loads(line) for line in (HERE / split).read_text("utf8").splitlines()]


def csvfile(filename, data, fields=None):
    with (OUT/filename).open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.DictWriter(f,fieldnames=fields or list(data[0]))
        w.writeheader()
        w.writerows(data)


def classifier(name):
    return {
        "NB": MultinomialNB(alpha=.2),
        "Logistic": LogisticRegression(C=4,max_iter=500,random_state=SEED),
        "SVM": LinearSVC(C=1,dual=True,random_state=SEED,max_iter=5000),
        "Forest": RandomForestClassifier(n_estimators=100,max_features="sqrt",
                    min_samples_leaf=2,n_jobs=2,random_state=SEED),
        "KNN": KNeighborsClassifier(n_neighbors=7,weights="distance",metric="cosine",algorithm="brute"),
    }[name]


def experiment():
    OUT.mkdir(exist_ok=True,parents=True)
    MODELS.mkdir(exist_ok=True)
    train, val = (load("processed/"+s+".jsonl") for s in ("train","validation"))
    original = {r["id"]:r for r in load("validation.jsonl")}
    raw = [original[r["id"]]["question"] for r in val]
    x, z = ([r["question"] for r in group] for group in (train,val))
    y, truth = (np.array([r["expected_intent"] for r in group]) for group in (train,val))
    assert list(map(preprocess,raw)) == z and set(y)==set(truth)==set(LABELS)
    assert not set(map(fingerprint,x)).intersection(map(fingerprint,z))
    assert all(original[r["id"]]["expected_intent"]==r["expected_intent"] for r in val)
    metrics, detail, mistakes, matrix = [], [], [], {}

    def score(name, pred, fit, elapsed, size):
        assert len(pred)==len(val) and set(pred)<=set(LABELS)
        rep = classification_report(truth,pred,labels=LABELS,output_dict=True,zero_division=0)
        avg = rep["macro avg"]
        metrics.append(dict(name=name,accuracy=rep["accuracy"],macro_f1=avg["f1-score"],
            precision=avg["precision"],recall=avg["recall"],weighted_f1=rep["weighted avg"]["f1-score"],
            fit_s=fit,predict_ms=elapsed*1000/len(val),size_mb=size))
        print(metrics[-1],flush=True)
        matrix[name]=confusion_matrix(truth,pred,labels=LABELS).tolist()
        for k in LABELS:
            detail.append(dict(model=name,label=k,**rep[k]))
        for i, guess in enumerate(pred):
            if truth[i]!=guess:
                mistakes.append(dict(model=name,id=val[i]["id"],question=raw[i],
                                     expected=truth[i],predicted=guess))
        csvfile("model_comparison.csv",metrics)
        csvfile("per_class.csv",detail)
        csvfile("errors.csv",mistakes,["model","id","question","expected","predicted"])
        (OUT/"confusion.json").write_text(json.dumps(matrix,indent=2),"utf8")

    pred,elapsed=json.loads(worker(raw=raw))
    score("Rules",pred,0,elapsed,0)
    vec=tfidf()
    start=perf_counter()
    a=vec.fit_transform(x)
    fit_vec=perf_counter()-start
    start=perf_counter()
    b=vec.transform(z)
    predict_vec=perf_counter()-start
    print("TF-IDF",a.shape,b.shape,flush=True)
    for name in ("NB","Logistic","SVM","Forest","KNN"):
        if name=="KNN":
            a,fit_vec=cached_vectors(x)
            b,predict_vec=cached_vectors(z)
        start=perf_counter()
        model=classifier(name).fit(a,y)
        fit=perf_counter()-start
        start=perf_counter()
        pred=np.concatenate([model.predict(b[i:i+128]) for i in range(0,len(val),128)])
        elapsed=perf_counter()-start
        artifact = dict(encoder=MODEL,model=model) if name=="KNN" else Pipeline([("features",vec),("classifier",model)])
        path=MODELS/(name+".joblib")
        joblib.dump(artifact,path,compress=2)
        score(name,pred,fit+fit_vec,elapsed+predict_vec,path.stat().st_size/1e6)
        del artifact,model
    best=max(metrics[1:],key=lambda row:row["macro_f1"])["name"]
    shutil.copyfile(MODELS/(best+".joblib"), MODELS/"best_model.joblib")
    info=dict(best=best,train=len(x),validation=len(z),seed=SEED,labels=LABELS,metrics=metrics)
    (OUT/"metrics.json").write_text(json.dumps(info,indent=2),"utf8")
    print("Selected",best,flush=True)


if __name__=="__main__":
    with threadpool_limits(limits=2):
        experiment()
