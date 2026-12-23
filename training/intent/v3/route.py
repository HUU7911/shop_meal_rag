"""Offline intent decision. A clarification never exposes an actionable intent."""
import json
import sys

import joblib

from ..preprocessing import fingerprint, preprocess
from .dataset import MODEL, REPORT

PROMPT = "Bạn muốn tìm món, hỏi về một món cụ thể, xem đơn đã đặt hay hỏi chính sách của quán?"


def decide(question, label, confidence, threshold):
    accept = bool(fingerprint(preprocess(question))) and confidence >= threshold
    return dict(intent=str(label) if accept else None, confidence=float(confidence),
                action="route" if accept else "clarify", message=None if accept else PROMPT)


class Router:
    def __init__(self):
        self.model = joblib.load(MODEL)
        self.threshold = json.loads((REPORT/"metrics.json").read_text("utf8"))["threshold"]

    def route(self, question):
        p = self.model.predict_proba([preprocess(question)])[0]
        return decide(question,self.model.classes_[p.argmax()],p.max(),self.threshold)


if __name__ == "__main__":
    router = Router()
    for question in sys.argv[1:]:
        print(json.dumps(router.route(question),ensure_ascii=False))
