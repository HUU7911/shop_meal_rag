"""Five grouped folds. Fit vocabulary inside each fold, shared across candidates."""
import json
import time

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from ..build import fold
from ..features import tfidf
from ..preprocessing import fingerprint
from .dataset import BASE, MODEL, REPORT, SEED, read

GRID = {
    "svm1": LinearSVC(C=1, dual=True, random_state=SEED, max_iter=5000),
    "svm2": LinearSVC(C=.4, class_weight="balanced", dual=True, random_state=SEED, max_iter=5000),
    "svm3": LinearSVC(C=2, class_weight="balanced", dual=True, random_state=SEED, max_iter=5000),
    "lr1": LogisticRegression(C=4, max_iter=500),
    "lr2": LogisticRegression(C=1, class_weight="balanced", max_iter=500),
    "nb1": MultinomialNB(alpha=.2),
    "nb2": MultinomialNB(alpha=.05, fit_prior=False),
}


def features(profile):
    vec = tfidf()
    if profile == "folded":
        vec.set_params(word__preprocessor=fold, char__preprocessor=fold,
                       word__min_df=3, char__min_df=3, char__ngram_range=(2, 5))
    return vec


def folds(x, y, groups):
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    parts = list(cv.split(x, y, groups))
    for a,b in parts:
        if set(groups[a]) & set(groups[b]) or set(y[b]) != set(y) or set(y[a]) != set(y):
            raise ValueError("Invalid template partition")
    return parts


def main():
    from sklearn.base import clone
    REPORT.mkdir(exist_ok=True, parents=True)
    MODEL.parent.mkdir(exist_ok=True)
    rows = read(BASE / "train.jsonl")
    x = np.array([r["question"] for r in rows], dtype=object)
    y = np.array([r["expected_intent"] for r in rows])
    g = np.array([fingerprint(r["template"]) for r in rows])
    parts = folds(x, y, g)
    trials = []
    started = time.monotonic()
    for profile in ("original","folded"):
        scores = {k:[] for k in GRID}
        for i,(a,b) in enumerate(parts):
            vec = features(profile)
            train = vec.fit_transform(x[a])
            hold = vec.transform(x[b])
            for name, model in GRID.items():
                pred = clone(model).fit(train,y[a]).predict(hold)
                scores[name].append(float(f1_score(y[b],pred,average="macro")))
            print(profile, i+1, len(b), round(time.monotonic()-started,1),
                  {k:round(s[-1],4) for k,s in scores.items()},flush=True)
        for name,values in scores.items():
            trials.append(dict(profile=profile, model=name, mean=float(np.mean(values)),
                               std=float(np.std(values)), scores=values,
                               params=GRID[name].get_params()))
    trials.sort(key=lambda r:-r["mean"])
    (REPORT/"cv.json").write_text(json.dumps(trials,indent=2),"utf8")
    win = trials[0]
    print("Selected",win,flush=True)
    base = Pipeline([("features",features(win["profile"])),("model",clone(GRID[win["model"]]))])
    # ensemble=False learns sigmoid calibration from out-of-fold scores, then refits on all train.
    calibrated = CalibratedClassifierCV(base, method="sigmoid", cv=parts, ensemble=False, n_jobs=1)
    calibrated.fit(x,y)
    joblib.dump(calibrated, MODEL, compress=2)
    print("Saved",MODEL,round(time.monotonic()-started,1),flush=True)


if __name__=="__main__":
    with threadpool_limits(limits=2):
        main()
