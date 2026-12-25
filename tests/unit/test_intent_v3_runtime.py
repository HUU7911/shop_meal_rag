import unittest
from unittest.mock import patch

from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.intent_router import IntentRouter


class TestRuntime(unittest.TestCase):
    def test_missing(self):
        with patch("mb_02_embedding.app.rag.intent_ml.Model", side_effect=FileNotFoundError):
            router = IntentRouter(enabled=True)
        self.assertIsNone(router.model)
        self.assertEqual(router.route("xin chào"), Intent.SMALLTALK)

    def test_policy(self):
        router = IntentRouter()
        with patch.object(router, "model") as model:
            model.threshold = .5
            model.predict.return_value = ("ORDER_STATUS", .3)
            self.assertIsNone(router.route("cái đó"))
            self.assertEqual(router.route("đơn #123"), Intent.ORDER_STATUS)
            self.assertEqual(router.route("hủy đơn thế nào"), Intent.FAQ_POLICY)
            model.predict.side_effect = RuntimeError()
            self.assertEqual(router.route("khác"), Intent.FAQ_POLICY)
