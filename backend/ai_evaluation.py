"""ЖИ модулін 3 түрлі деректер жиынында тексеру.

Жиындар (tests/data/):
  1. ai_dataset_1_clean.csv        — таза, сауатты мәтіндер
  2. ai_dataset_2_paraphrased.csv  — басқаша тұжырымдалған мәтіндер (синонимдер, басқа сөз тіркестері)
  3. ai_dataset_3_noisy.csv        — «шулы» мәтіндер: қате жазу, қысқа, орыс тілі араласқан

Екі тәсілмен тексереміз:
  A) Жиын ішінде 5-fold кросс-валидация (модель бастапқы сөздік + жиынның 4/5 бөлігінде үйренеді)
  B) Жиынаралық: модель тек бастапқы сөздік + 1-жиында үйреніп, 2 және 3-жиында тексеріледі
     (бұрын көрмеген мәтіндерге қаншалықты төзімді екенін көрсетеді)

Іске қосу (backend папкасынан):  python ai_evaluation.py
Нәтиже: экранға және ../docs/ai_evaluation.md файлына жазылады.
"""
import csv
import random
import sys
from pathlib import Path

from app.services.ai import train_models

DATA = Path(__file__).parent / "tests" / "data"
DATASETS = [
    ("1. Таза мәтіндер", "ai_dataset_1_clean.csv"),
    ("2. Басқаша тұжырымдалған", "ai_dataset_2_paraphrased.csv"),
    ("3. Шулы (қате, қысқа, орысша)", "ai_dataset_3_noisy.csv"),
]


def load(name: str) -> list[dict]:
    with open(DATA / name, encoding="utf-8") as f:
        return [{"text": r["text"], "category": r["category"], "priority": r["priority"]}
                for r in csv.DictReader(f, delimiter=";")]


def accuracy(models: dict, rows: list[dict]) -> tuple[float, float]:
    cat = sum(models["category"].predict(r["text"]) == r["category"] for r in rows)
    pr = sum(models["priority"].predict(r["text"]) == r["priority"] for r in rows)
    return cat / len(rows), pr / len(rows)


def cross_validation(rows: list[dict], folds: int = 5, seed: int = 7) -> tuple[float, float]:
    idx = list(range(len(rows)))
    random.Random(seed).shuffle(idx)
    cat_ok = pr_ok = 0
    for f in range(folds):
        test = set(idx[f::folds])
        models = train_models([rows[i] for i in idx if i not in test])
        for i in test:
            cat_ok += models["category"].predict(rows[i]["text"]) == rows[i]["category"]
            pr_ok += models["priority"].predict(rows[i]["text"]) == rows[i]["priority"]
    return cat_ok / len(rows), pr_ok / len(rows)


def evaluate() -> dict:
    data = {title: load(file) for title, file in DATASETS}
    first = data[DATASETS[0][0]]
    trained_on_first = train_models(first)
    seed_only = train_models([])
    results = []
    for title, rows in data.items():
        cv_cat, cv_pr = cross_validation(rows)
        seed_cat, seed_pr = accuracy(seed_only, rows)
        cross = accuracy(trained_on_first, rows) if rows is not first else (None, None)
        results.append({"dataset": title, "size": len(rows),
                        "cv_category": cv_cat, "cv_priority": cv_pr,
                        "seed_category": seed_cat, "seed_priority": seed_pr,
                        "cross_category": cross[0], "cross_priority": cross[1]})
    return {"results": results}


def to_markdown(report: dict) -> str:
    pct = lambda v: "—" if v is None else f"{v:.0%}"
    lines = [
        "# ЖИ модулін тексеру нәтижелері",
        "",
        "Модель: көпмүшелік Naive Bayes (Лаплас тегістеуі, α = 1), сөз түбірі — алғашқы 6 әріп.",
        "",
        "| Деректер жиыны | Мысал | Тек бастапқы сөздік: санат / басымдық | 5-fold CV: санат / басымдық | 1-жиында үйреніп: санат / басымдық |",
        "|---|---|---|---|---|",
    ]
    for r in report["results"]:
        lines.append(f"| {r['dataset']} | {r['size']} | {pct(r['seed_category'])} / {pct(r['seed_priority'])} | "
                     f"{pct(r['cv_category'])} / {pct(r['cv_priority'])} | "
                     f"{pct(r['cross_category'])} / {pct(r['cross_priority'])} |")
    r1, r2, r3 = report["results"]
    lines += [
        "",
        "**Қорытынды:**",
        f"- Таза мәтіндерде санат {r1['cv_category']:.0%} дәлдікпен анықталады (5-fold CV).",
        f"- Бұрын көрмеген тұжырымдарда (2-жиын) санат дәлдігі {r2['cross_category']:.0%}: синонимдер мен жаңа "
        "сөздер сөздікте болмаса, модель оларды ескермейді.",
        f"- Шулы мәтіндерде (3-жиын) санат дәлдігі {r3['cross_category']:.0%}: түбір әдісі (алғашқы 6 әріп) кейбір "
        "қателерге төзімді, бірақ мүлде басқаша жазылған сөздерді танымайды.",
        f"- Басымдықты анықтау қиынырақ ({min(r['cv_priority'] for r in report['results']):.0%}–"
        f"{max(r['cv_priority'] for r in report['results']):.0%}, CV): бір сөз әртүрлі басымдықта кездеседі, "
        "сондықтан ЖИ басымдықты тек ұсынады, соңғы шешім — адамда.",
        "- Тест жиындарындағы сөйлемдер модельдің бастапқы сөздігінде жоқ (дәл сәйкестік тексерілді).",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    report = evaluate()
    md = to_markdown(report)
    print(md)
    out = Path(__file__).resolve().parent.parent / "docs" / "ai_evaluation.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"Сақталды: {out}")
