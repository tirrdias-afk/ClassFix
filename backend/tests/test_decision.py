"""Шешім қабылдау (SAW): алгоритмнің дұрыстығы және API."""
import pytest

from app.services.saw import explain, saw

CRITERIA = [
    {"id": 1, "name": "Баға", "weight": 0.5, "is_benefit": False},
    {"id": 2, "name": "Сапа", "weight": 0.5, "is_benefit": True},
]


def test_saw_manual_calculation():
    """Қолмен есептелген мысал:
    A: баға 100, сапа 8   →  r_баға = 100/100 = 1.0,  r_сапа = 8/10 = 0.8  →  S = 0.5·1 + 0.5·0.8 = 0.90
    B: баға 200, сапа 10  →  r_баға = 100/200 = 0.5,  r_сапа = 10/10 = 1.0 →  S = 0.5·0.5 + 0.5·1 = 0.75
    """
    result = saw([{"id": "A", "name": "A", "values": {1: 100, 2: 8}},
                  {"id": "B", "name": "B", "values": {1: 200, 2: 10}}], CRITERIA)
    assert result["best"]["name"] == "A"
    scores = {r["name"]: r["score"] for r in result["ranking"]}
    assert scores["A"] == pytest.approx(0.90)
    assert scores["B"] == pytest.approx(0.75)
    assert "«A»" in explain(result, CRITERIA)


def test_saw_weights_are_normalized():
    crit = [dict(c, weight=w) for c, w in zip(CRITERIA, (2, 2))]  # 2 және 2 → 0.5 және 0.5
    result = saw([{"name": "A", "values": {1: 100, 2: 8}}, {"name": "B", "values": {1: 200, 2: 10}}], crit)
    assert result["weights"] == {1: 0.5, 2: 0.5}


def test_saw_weight_changes_decision():
    """Сапаның салмағы көп болса — қымбат бірақ сапалы B жеңеді."""
    crit = [dict(CRITERIA[0], weight=0.1), dict(CRITERIA[1], weight=0.9)]
    result = saw([{"name": "A", "values": {1: 100, 2: 8}}, {"name": "B", "values": {1: 200, 2: 10}}], crit)
    assert result["best"]["name"] == "B"


def test_saw_errors():
    with pytest.raises(ValueError):
        saw([], CRITERIA)
    with pytest.raises(ValueError):
        saw([{"name": "A", "values": {1: 100}}], CRITERIA)  # сапа мәні жоқ
    with pytest.raises(ValueError):
        saw([{"name": "A", "values": {1: -5, 2: 3}}], CRITERIA)


def test_decide_api(client, admin, teacher, new_issue):
    h = admin["headers"]
    crit = client.get("/decision/criteria", headers=h).json()
    ids = [c["id"] for c in crit]
    iid = new_issue["id"]
    assert client.post(f"/issues/{iid}/decide", headers=h).status_code == 400  # нұсқа жоқ
    client.post(f"/issues/{iid}/options", headers=h, json={"name": "Жөндеу", "values": dict(zip(ids, [15000, 2, 6, 3]))})
    client.post(f"/issues/{iid}/options", headers=h, json={"name": "Жаңасы", "values": dict(zip(ids, [250000, 7, 10, 24]))})
    assert client.post(f"/issues/{iid}/options", headers=teacher["headers"],
                       json={"name": "Мұғалім", "values": dict(zip(ids, [1, 1, 1, 1]))}).status_code == 403
    assert client.post(f"/issues/{iid}/options", headers=h,
                       json={"name": "Толық емес", "values": {ids[0]: 1}}).status_code == 400
    result = client.post(f"/issues/{iid}/decide", headers=h).json()
    assert result["best"]["name"] == "Жөндеу"
    options = client.get(f"/issues/{iid}/options", headers=h).json()
    assert sum(o["is_chosen"] for o in options) == 1
