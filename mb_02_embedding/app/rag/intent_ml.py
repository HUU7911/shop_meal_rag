"""Read data-only LinearSVC export. No pickle or network access at runtime."""
import gzip
import json
from pathlib import Path

from training.intent.preprocessing import preprocess

ARTIFACT = Path(__file__).with_name("intent_v3.json.gz")


class Model:
    def __init__(self, path=ARTIFACT):
        import numpy as np
        from sklearn.feature_extraction.text import TfidfVectorizer

        with gzip.open(path, "rt", encoding="utf8") as f:
            data = json.load(f)
        self.labels = data["labels"]
        self.threshold = data["threshold"]
        if not 0 < self.threshold <= 1:
            raise ValueError("Invalid threshold")
        self.vectors = []
        for part in data["parts"]:
            vec = TfidfVectorizer(vocabulary=part["vocab"], dtype=np.float32,
                                  analyzer=part["analyzer"], token_pattern=part["pattern"],
                                  ngram_range=tuple(part["range"]), sublinear_tf=True)
            vec.idf_ = np.asarray(part["idf"], dtype=np.float32)
            self.vectors.append(vec)
        self.weights = np.array(data["weights"])
        self.bias = np.array(data["bias"])
        self.a, self.b = np.array(data["sigmoid"]).T
        self.predict("xin chào")

    def probabilities(self, questions):
        import numpy as np
        from scipy.sparse import hstack
        from scipy.special import expit

        texts = [preprocess(q) for q in questions]
        x = hstack([vec.transform(texts) for vec in self.vectors], format="csr")
        p = expit(-(self.a * (x @ self.weights.T + self.bias) + self.b))
        p /= p.sum(axis=1, keepdims=True)
        if not np.isfinite(p).all() or p.shape != (len(texts),len(self.labels)):
            raise ValueError("Invalid probability")
        return p

    def predict(self, question):
        p = self.probabilities([question])[0]
        return self.labels[p.argmax()], float(p.max())
