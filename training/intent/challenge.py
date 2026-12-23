"""Post-selection stress check on 300 separately authored, synthetic utterances."""
import json
from collections import Counter

import joblib
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from threadpoolctl import threadpool_limits

from .features import HERE, MODEL, cached_vectors, worker
from .preprocessing import fingerprint, preprocess
from .train import LABELS, MODELS, OUT, csvfile, load


def main():
    rows=load("challenge.jsonl")
    if Counter(r["expected_intent"] for r in rows) != {label:50 for label in LABELS}:
        raise ValueError("Expected 50 probes per intent")
    q=[r["question"] for r in rows]
    texts=list(map(preprocess,q))
    truth=[r["expected_intent"] for r in rows]
    keys=set(map(fingerprint,texts))
    assert len(keys)==len(rows)==len(set(r["id"] for r in rows))
    for split in ("train","validation"):
        seen={fingerprint(r["question"]) for r in load("processed/"+split+".jsonl")}
        assert not keys & seen, keys & seen
    results=[]
    mistakes=[]
    matrices={}
    detail=[]
    for name in ("Rules","NB","Logistic","SVM","Forest","KNN"):
        if name=="Rules":
            pred=json.loads(worker(raw=q))[0]
        else:
            loaded=joblib.load(MODELS/(name+".joblib"))
            if name=="KNN":
                assert loaded["encoder"]==MODEL
                pred=loaded["model"].predict(cached_vectors(texts)[0])
            else:
                pred=loaded.predict(texts)
        rep=classification_report(truth,pred,labels=LABELS,output_dict=True,zero_division=0)
        matrices[name]=confusion_matrix(truth,pred,labels=LABELS).tolist()
        results.append(dict(model=name,accuracy=rep["accuracy"],macro_f1=rep["macro avg"]["f1-score"],
                            correct=int(np.trace(matrices[name]))))
        for label in LABELS:
            detail.append(dict(model=name,label=label,**rep[label]))
        for i,guess in enumerate(pred):
            if guess!=truth[i]:
                mistakes.append(dict(model=name,**rows[i],predicted=guess))
        print(results[-1])
    csvfile("challenge.csv",results)
    csvfile("challenge_per_class.csv",detail)
    csvfile("challenge_errors.csv",mistakes,["model","id","question","expected_intent","predicted"])
    (OUT/"challenge_matrices.json").write_text(json.dumps(matrices,indent=2),"utf8")
    print("SVM",LABELS,matrices["SVM"])


if __name__=="__main__":
    with threadpool_limits(limits=2):
        main()
