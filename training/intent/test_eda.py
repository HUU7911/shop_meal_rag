import unittest

from .eda import separate
from .preprocessing import fingerprint, preprocess


class IntentTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(preprocess("  MI\u0300NH   ko ăn   cay ? "), "mình không ăn cay?")
        self.assertEqual(preprocess("Mik ăn đc ko"), "mình ăn được không")
        self.assertEqual(fingerprint("Đồ Ăn!"), "do an")
        self.assertEqual(preprocess("đơn #12345 tới chưa"), "đơn order_id tới chưa")
        self.assertEqual(preprocess("don hang 23456"), "don hang order_id")
        self.assertEqual(preprocess("đơn 50000 đồng, 3 món 50k"), "đơn 50000 đồng, 3 món 50k")

    def test_filter(self):
        def row(i, split, label):
            return dict(id=i, split=split, expected_intent=label, key="abc")
        a, b = row(1, "train", "a"), row(2, "test", "a")
        self.assertEqual(separate([a, b], set())[0], [b])
        self.assertFalse(separate([a, b], {"abc"})[0])
        self.assertFalse(separate([a, row(3, "test", "b")], set())[0])
