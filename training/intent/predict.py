"""Local validation model. Load only trusted artifacts created by train.py."""
import sys

import joblib

from .features import HERE, MODEL, embed
from .preprocessing import preprocess


def predict(questions, name="best_model"):
    if name not in {"NB","Logistic","SVM","Forest","KNN","best_model"}:
        raise ValueError(name)
    artifact=joblib.load(HERE/"models"/(name+".joblib"))
    texts=[preprocess(q) for q in questions]
    if isinstance(artifact,dict):
        if artifact["encoder"]!=MODEL:
            raise ValueError("Encoder mismatch")
        return artifact["model"].predict(embed(texts))
    return artifact.predict(texts)


if __name__=="__main__":
    for label,q in zip(predict(sys.argv[1:]),sys.argv[1:],strict=True):
        print(label,q)
