"""Run python -m training.allergy.train. Independent binary detector, no customer data."""
import json

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix

from mb_02_embedding.app.rag.allergy import normalize, MODEL, score

foods = "gà|thịt gà|trứng|sữa|cua|tôm|đậu phộng|cá|hải sản|gluten|đậu nành|lạc|mè|bò|hạt điều|bột mì".split("|")
positive = [
    "dị ứng {}", "mình dị ứng với {}", "em bị dị ứng {} thì sao", "tôi dị ứng {} ăn được món gì",
    "bé nhà mình dị ứng {}", "ăn {} là bị ngứa", "cứ ăn {} là nổi mề đay",
    "tôi ăn {} bị nổi mẩn", "mình không dung nạp {}", "em bị dị ưng nặng với {}",
    "tui dị ứg {}", "mình mẫn cảm với {}", "mình bị kích ứng khi ăn {}",
    "ăn {} là phát ban", "tôi bị dịứng {}", "dị ứng {} có món nào dưới 50k",
    "mình bị di ung {} gợi ý cơm", "ăn {} là sưng môi", "dị ứng {} và tôm",
]
negative = [
    "cho tôi {}", "món {} còn không", "tôi thích ăn {}", "cơm {} giá bao nhiêu",
    "mình không thích {}", "tôi ăn {} rồi", "tôi muốn đổi món {}", "món này có {} không",
    "bỏ {} nhé", "bé nhà mình thích {}", "có món nào dưới 50k với {}",
    "mình không bị dị ứng {}", "tôi không dị ứng với {}", "gợi ý {} đi",
    "mình bị trừ tiền khi đặt {}", "cho tôi đặt thêm {}", "mình không ăn {}",
]
holdout = {
    1: ["tôi bị dị ứng với gà", "toi bi di ung tom va cua", "con mình cứ ăn cá là nổi mề đay",
        "ăn trứng xong nổi mẩn", "bé không dung nạp lactose", "em mẫn cảm với hạnh nhân",
        "ăn đậu nành bị ngứa", "tui dịứng với mực", "dị ứg hạt óc chó", "ăn lạc xong sưng môi"],
    0: ["tôi muốn ăn cơm gà", "cơm gà xối mỡ còn hàng không", "cho mình xem menu",
        "đơn của tôi đâu", "tôi không dị ứng gà", "tôi bị giao nhầm món", "cơm cơ",
        "không thêm trứng", "tôi thích trà sữa", "ăn cua giá bao nhiêu"],
}


def train():
    rows = {normalize(t.format(f)): y for y, templates in enumerate([negative, positive])
            for t in templates for f in foods}
    test = {normalize(q): y for y, queries in holdout.items() for q in queries}
    assert rows.keys().isdisjoint(test)
    vec = CountVectorizer(binary=True, ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b")
    clf = LogisticRegression(C=4, max_iter=500).fit(vec.fit_transform(rows.keys()), list(rows.values()))
    model = dict(bias=clf.intercept_[0], weights=dict(zip(vec.get_feature_names_out(), clf.coef_[0])))
    predictions = [int(score(q, model) >= 0) for q in test]
    assert predictions == clf.predict(vec.transform(test.keys())).tolist()
    print("Train", len(rows), "held out", len(test), "confusion", confusion_matrix(list(test.values()), predictions))
    print("Errors", [q for q, p in zip(test, predictions) if test[q] != p])
    MODEL.write_text(json.dumps(model, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf8")


if __name__ == "__main__":
    train()
