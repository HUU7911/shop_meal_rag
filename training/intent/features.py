import hashlib
import json
import os
import subprocess
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

HERE = Path(__file__).resolve().parent
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def tfidf():
    args = dict(min_df=2, sublinear_tf=True, dtype=np.float32)
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b", **args)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), **args)),
    ])


def worker(**request):
    project = os.getenv("INTENT_COMPOSE_PROJECT", "ai3608qa")
    code = (HERE / "worker.py").read_text("utf8")
    return subprocess.run(
        ["docker","compose","-p",project,"exec","-T","-e","HF_HUB_OFFLINE=1",
         "chatbot","python","-c",code], cwd=HERE.parents[1],
        input=json.dumps(request).encode(), stdout=subprocess.PIPE, check=True,
    ).stdout


def embed(questions):
    data = worker(questions=questions, model=MODEL)
    matrix = np.frombuffer(data, dtype="<f4").reshape(len(questions), 384)
    if not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-4):
        raise ValueError("Invalid MiniLM vectors")
    return matrix


def cached_vectors(questions):
    key = hashlib.sha256(json.dumps([MODEL,questions]).encode() +
                         (HERE/"worker.py").read_bytes()).hexdigest()
    base = HERE / ".vectors"
    base.mkdir(exist_ok=True)
    path = base / (key + ".npz")
    if not path.exists():
        start = perf_counter()
        matrix = embed(questions)
        np.savez(path, vectors=matrix, seconds=perf_counter()-start)
    with np.load(path, allow_pickle=False) as f:
        return f["vectors"], float(f["seconds"])
