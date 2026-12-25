"""Run after training. Re-evaluate the saved candidate on validation only."""
import csv
import json
import unittest

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score
from threadpoolctl import threadpool_limits

from .features import tfidf
from .predict import predict
from .train import LABELS, MODELS, OUT, load


class TestExperiment(unittest.TestCase):
    def test_vectorizer(self):
        vectorizer = tfidf()
        train = vectorizer.fit_transform(["cơm gà", "cơm gà ngon"])
        valid = vectorizer.transform(["zzzzzzz"])
        self.assertEqual(train.shape[1], valid.shape[1])
        self.assertEqual(valid.nnz, 0)

    @unittest.skipUnless((OUT/"metrics.json").exists(), "Train models first")
    def test_outputs(self):
        info = json.loads((OUT/"metrics.json").read_text("utf8"))
        matrices = json.loads((OUT/"confusion.json").read_text("utf8"))
        self.assertEqual(set(matrices), {"Rules","NB","Logistic","SVM","KNN","Forest"})
        rows = load("processed/validation.jsonl")
        raw = {r["id"]:r["question"] for r in load("validation.jsonl")}
        truth = [r["expected_intent"] for r in rows]
        with (OUT/"errors.csv").open(encoding="utf-8-sig") as f:
            errors = list(csv.DictReader(f))
        for metric in info["metrics"]:
            name = metric["name"]
            mat = np.array(matrices[name])
            self.assertEqual(mat.sum(), len(rows))
            self.assertAlmostEqual(mat.trace()/len(rows), metric["accuracy"])
            self.assertEqual(sum(r["model"]==name for r in errors),len(rows)-mat.trace())
            if name!="Rules":
                self.assertTrue((MODELS/(name+".joblib")).exists())
        winner = max((r for r in info["metrics"] if r["name"]!="Rules"),key=lambda r:r["macro_f1"])
        self.assertEqual(info["best"], winner["name"])
        with threadpool_limits(limits=2):
            pred = predict([raw[r["id"]] for r in rows])
        self.assertAlmostEqual(f1_score(truth,pred,average="macro"),winner["macro_f1"])
        self.assertEqual(confusion_matrix(truth,pred,labels=LABELS).tolist(),matrices[info["best"]])
