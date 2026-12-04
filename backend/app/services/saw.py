"""Шешім қабылдау әдісі: SAW (Simple Additive Weighting — қарапайым салмақталған қосынды).

Алгоритм:
  1. Әр критерийдің мәндерін 0..1 аралығына келтіреміз (нормализация):
       • «пайда» критерийі (көп болған жақсы, мыс. сапа):   r = x / max(x)
       • «шығын» критерийі (аз болған жақсы, мыс. баға):    r = min(x) / x
  2. Салмақтарды қосындысы 1 болатындай етеміз: w = w / Σw
  3. Нұсқаның балы: S = Σ (w_j · r_ij)
  4. Ең жоғары балл жинаған нұсқа — ең тиімді.
"""


def saw(options: list[dict], criteria: list[dict]) -> dict:
    """options:  [{"id", "name", "values": {criterion_id: сан}}]
    criteria: [{"id", "name", "weight", "is_benefit"}]
    Қайтарады: {"weights", "ranking": [{id, name, score, normalized, contributions}], "best"}"""
    if not options:
        raise ValueError("Салыстыру үшін кемінде бір нұсқа керек")
    if not criteria:
        raise ValueError("Критерийлер жоқ")

    total_w = sum(float(c["weight"]) for c in criteria)
    if total_w <= 0:
        raise ValueError("Критерийлердің салмақтары нөлден үлкен болуы керек")
    weights = {c["id"]: float(c["weight"]) / total_w for c in criteria}

    # Әр критерий бойынша min және max
    columns = {}
    for c in criteria:
        vals = []
        for o in options:
            v = o["values"].get(c["id"])
            if v is None:
                raise ValueError(f"«{o['name']}» нұсқасында «{c['name']}» мәні жоқ")
            v = float(v)
            if v < 0:
                raise ValueError("Мәндер теріс болмауы керек")
            vals.append(v)
        columns[c["id"]] = (min(vals), max(vals))

    ranking = []
    for o in options:
        normalized, contributions = {}, {}
        for c in criteria:
            x = float(o["values"][c["id"]])
            lo, hi = columns[c["id"]]
            if c["is_benefit"]:
                r = x / hi if hi > 0 else 1.0
            else:
                r = lo / x if x > 0 else 1.0  # 0 баға/мерзім — ең жақсы
            normalized[c["id"]] = round(r, 4)
            contributions[c["id"]] = round(weights[c["id"]] * r, 4)
        ranking.append({
            "id": o.get("id"),
            "name": o["name"],
            "score": round(sum(contributions.values()), 4),
            "normalized": normalized,
            "contributions": contributions,
        })
    ranking.sort(key=lambda r: -r["score"])
    return {"weights": {k: round(v, 4) for k, v in weights.items()},
            "ranking": ranking, "best": ranking[0]}


def explain(result: dict, criteria: list[dict]) -> str:
    """Ең тиімді нұсқаның неге таңдалғанын қарапайым тілмен түсіндіру."""
    best = result["best"]
    names = {c["id"]: c["name"] for c in criteria}
    strong = sorted(best["contributions"].items(), key=lambda kv: -kv[1])[:2]
    reasons = ", ".join(f"{names[cid]} ({best['normalized'][cid]:.2f})" for cid, _ in strong)
    text = f"Ең тиімді нұсқа — «{best['name']}» ({best['score']:.3f} балл). Негізгі артықшылықтары: {reasons}."
    if len(result["ranking"]) > 1:
        second = result["ranking"][1]
        diff = best["score"] - second["score"]
        text += f" Екінші орындағы «{second['name']}» нұсқасынан {diff:.3f} балл артық."
    return text
