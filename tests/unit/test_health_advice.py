"""Luật chọn món theo sức khỏe, chạy trên dữ liệu thật trong data/."""

import asyncio

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools.health_advice import evaluate, health_answer, load_rules
from mb_02_embedding.app.rag.tools.nutrition_search import _knowledge
from mb_02_embedding.app.rag.types import HistoryTurn


def ask(question, allow_draft=True):
    return asyncio.run(health_answer(FileProductClient(), question, [], allow_draft=allow_draft))


def test_unrelated_question_passes_through():
    assert ask("Phí giao hàng bao nhiêu?") is None


def test_draft_rules_are_blocked_by_default():
    assert "chờ chuyên gia duyệt" in ask("Tôi bị tiểu đường nên ăn gì?", allow_draft=False)


def test_suggests_only_suitable_dishes():
    answer = ask("Tôi bị tiểu đường nên ăn gì?")
    names = [d["mon_goc"] for d in _knowledge().values() if f"**{d['ten']}**" in answer]
    assert names
    for name in names:
        for d in _knowledge().values():
            if d["mon_goc"] == name:
                assert evaluate(d, ["type2_diabetes"])[0] == "phu_hop"


def test_no_diacritics():
    assert "đái tháo đường" in ask("toi bi tieu duong nen an gi").lower()


def test_kidney_never_recommends():
    assert "chưa thể chọn món" in ask("Tôi suy thận, gợi ý món giúp mình")


def test_pregnancy_out_of_scope():
    assert "ngoài phạm vi" in ask("Mình mang thai và bị tiểu đường, ăn gì?")


def test_emergency_first_even_when_draft_blocked():
    assert "115" in ask("Tôi cao huyết áp đang đau ngực", allow_draft=False)


def test_hypoglycemia_and_eating_disorder():
    assert "glucose" in ask("mình đang tụt đường quá")
    assert "chưa gợi ý món giảm cân" in ask("Mình nhịn ăn 2 ngày rồi, gợi ý món giảm cân")


def test_follow_up_keeps_condition_but_not_for_price():
    history = [HistoryTurn("user", "Tôi bị tiểu đường")]

    def follow(q):
        return asyncio.run(health_answer(FileProductClient(), q, history, allow_draft=True))

    assert "đái tháo đường" in follow("gợi ý món đi").lower()
    assert follow("món này giá bao nhiêu?") is None


def test_only_one_condition_drops_earlier_ones():
    history = [HistoryTurn("user", "Tôi bị tiểu đường")]
    answer = asyncio.run(health_answer(
        FileProductClient(), "tôi chỉ bị mỡ máu, gợi ý món", history, allow_draft=True
    ))
    assert "đái tháo đường" not in answer.lower()


def test_every_rule_file_evaluates_every_dish():
    for name, rule in load_rules().items():
        if "dish_rules" in rule:
            for dish in _knowledge().values():
                evaluate(dish, [name])