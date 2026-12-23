import json
import unittest

import numpy as np

from ..preprocessing import fingerprint, preprocess
from .dataset import BASE, HERE, MODEL, REPORT, read
from .route import Router, decide
from .tune import folds


class V3Tests(unittest.TestCase):
    def test_partitions(self):
        rows=read(BASE/"train.jsonl")
        keys={fingerprint(r["question"]) for r in rows}
        self.assertEqual(len(keys),len(rows))
        self.assertEqual(sum(r["source"]=="synthetic-v3" for r in rows),6000)
        for s in ["validation","test","challenge"]:
            self.assertTrue(keys.isdisjoint(fingerprint(preprocess(r["question"])) for r in read(HERE/(s+".jsonl"))))
        groups=np.array([fingerprint(r["template"]) for r in rows])
        y=np.array([r["expected_intent"] for r in rows])
        self.assertEqual(len(folds(np.arange(len(rows)),y,groups)),5)

    def test_boundary(self):
        self.assertIsNone(decide("hi","SMALLTALK",.69,.7)["intent"])
        self.assertIsNone(decide(" ? ","SMALLTALK",.99,.7)["intent"])
        self.assertEqual(decide("hi","SMALLTALK",.7,.7)["action"],"route")

    @unittest.skipUnless(MODEL.exists() and (REPORT/"metrics.json").exists(),"Run tune and evaluate")
    def test_saved(self):
        router=Router()
        m=json.loads((REPORT/"metrics.json").read_text("utf8"))
        rows=read(HERE/"processed/validation.jsonl")
        probs=router.model.predict_proba([r["question"] for r in rows])
        np.testing.assert_allclose(probs.sum(axis=1),1,atol=1e-6)
        self.assertEqual(int((probs.max(axis=1)<router.threshold).sum()),m["validation"]["policy"]["clarify"])
        self.assertEqual(router.route("")["action"],"clarify")
