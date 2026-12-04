"""Жасанды интеллект: алгоритм бөліктері, 3 деректер жиынында тексеру, API."""
import pytest

import ai_evaluation
from app.services.ai import NaiveBayes, linear_forecast, stem, tokenize


def test_tokenize_and_stem():
    assert stem("радиатордан") == stem("радиаторы") == "радиат"
    tokens = tokenize("Радиатордан су ағады және өте суық!")
    assert "радиат" in tokens and "және" not in tokens and "өте" not in tokens


def test_naive_bayes_learns_and_explains():
    nb = NaiveBayes().fit(["проектор істемейді", "компьютер істемейді", "кран ағып тұр", "су ағады"],
                          ["Электроника", "Электроника", "Сантехника", "Сантехника"])
    assert nb.predict("проектор қосылмайды") == "Электроника"
    proba = dict(nb.predict_proba("су ағып жатыр"))
    assert proba["Сантехника"] > 0.5 and sum(proba.values()) == pytest.approx(1.0)
    assert nb.explain("су ағып жатыр", "Сантехника")[0][0] in ("су", "ағып")


def test_linear_forecast():
    fc = linear_forecast([2, 4, 6, 8, 10])  # нақты сызық: y = 2 + 2t
    assert fc["next"] == pytest.approx(12.0)
    assert fc["slope"] == pytest.approx(2.0)
    assert fc["error"] == pytest.approx(0.0)
    assert linear_forecast([5, 3, 1, 0])["next"] >= 0  # болжам теріс болмайды


@pytest.fixture(scope="module")
def evaluation():
    return {r["dataset"]: r for r in ai_evaluation.evaluate()["results"]}


def test_ai_on_three_datasets(evaluation):
    """Талап: ЖИ жұмысын кемінде үш түрлі деректер жиынында тексеру."""
    assert len(evaluation) == 3
    clean, para, noisy = evaluation.values()
    assert clean["cv_category"] >= 0.85        # таза мәтіндер
    assert para["cross_category"] >= 0.6       # бұрын көрмеген тұжырымдар
    assert noisy["cross_category"] >= 0.6      # қате/қысқа/орысша мәтіндер
    for r in evaluation.values():
        assert r["cv_priority"] >= 0.4         # басымдық — кездейсоқтан (25%) жоғары


def test_ai_api(client, admin, teacher):
    r = client.post("/ai/classify", headers=teacher["headers"], json={"text": "Радиатордан су ағып жатыр"}).json()
    assert r["ok"] and r["category"]["name"] == "Сантехника" and r["category"]["id"]
    assert r["keywords"] and r["explanation"]
    assert client.post("/ai/classify", headers=teacher["headers"], json={"text": "?"}).json()["ok"] is False
    ins = client.get("/ai/insights", headers=admin["headers"]).json()
    assert len(ins["history"]) == 12 and "next" in ins["forecast"] and ins["limitations"]
    model = client.get("/ai/model", headers=admin["headers"]).json()
    assert model["examples"] >= 0 and "Naive Bayes" in model["method"]
