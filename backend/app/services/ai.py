"""ClassFix жасанды интеллекті.

1) Мәтінді жіктеу — көпмүшелік Naive Bayes (сыртқы кітапханасыз, өзіміз жаздық):
   өтінімнің тақырыбы мен сипаттамасына қарап САНАТЫН және БАСЫМДЫҒЫН болжайды.
     P(класс | сөздер) ∝ P(класс) · Π P(сөз | класс)
     P(сөз | класс) = (сөздің кластағы саны + α) / (кластағы барлық сөз + α·|сөздік|)   — Лаплас тегістеуі
   Түсіндіру: әр сөздің шешімге «салмағы» = log P(сөз|таңдалған класс) − орташа log P(сөз|басқа кластар).

2) Болжау — сызықтық регрессия (ең кіші квадраттар әдісі):
   соңғы 12 айдағы өтінімдер санынан келесі айдың санын болжайды.

3) Ұсыныстар — деректерге негізделген ережелер (жиі бұзылатын аудитория, ескі зат,
   өсіп келе жатқан санат, ұзақ жатқан шұғыл өтінім) және әрқайсысының себебі.
"""
import math
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

# ---------- Мәтінді өңдеу ----------

TOKEN_RE = re.compile(r"[a-zа-яёәғқңөұүһі0-9]+", re.IGNORECASE)
STOP_WORDS = {
    "және", "мен", "пен", "бен", "да", "де", "та", "те", "бұл", "сол", "осы", "бар", "жоқ", "өте",
    "қатты", "әлі", "ғой", "ма", "ме", "ба", "бе", "па", "пе", "үшін", "кезде", "біз", "мен", "сіз",
    "ол", "олар", "бір", "екі", "еді", "тұр", "болды", "болып", "керек", "мүмкін", "аудитория",
    "аудиторияда", "аудиториядағы", "и", "в", "на", "не", "с", "по", "у", "а", "что", "это", "очень",
}


def stem(word: str) -> str:
    """Қарапайым «түбір»: қазақ тілі жалғамалы, сондықтан сөздің алғашқы 6 әрпін аламыз
    (радиатор/радиатордан/радиаторы → «радиат»)."""
    return word[:6]


def tokenize(text: str) -> list[str]:
    words = TOKEN_RE.findall((text or "").lower())
    return [stem(w) for w in words if len(w) > 1 and w not in STOP_WORDS]


# ---------- Naive Bayes ----------

class NaiveBayes:
    def __init__(self, alpha: float = 1.0):
        self.alpha = alpha
        self.class_docs: Counter = Counter()
        self.word_counts: dict[str, Counter] = defaultdict(Counter)
        self.total_words: Counter = Counter()
        self.vocab: set[str] = set()
        self.n_docs = 0

    def fit(self, texts: list[str], labels: list[str]) -> "NaiveBayes":
        for text, label in zip(texts, labels):
            tokens = tokenize(text)
            self.class_docs[label] += 1
            self.n_docs += 1
            for t in tokens:
                self.word_counts[label][t] += 1
                self.total_words[label] += 1
                self.vocab.add(t)
        return self

    def _log_word(self, word: str, label: str) -> float:
        return math.log((self.word_counts[label][word] + self.alpha) /
                        (self.total_words[label] + self.alpha * max(len(self.vocab), 1)))

    def log_scores(self, tokens: list[str]) -> dict[str, float]:
        scores = {}
        for label, docs in self.class_docs.items():
            s = math.log(docs / self.n_docs)
            for t in tokens:
                if t in self.vocab:  # белгісіз сөздер есепке алынбайды
                    s += self._log_word(t, label)
            scores[label] = s
        return scores

    def predict_proba(self, text: str) -> list[tuple[str, float]]:
        scores = self.log_scores(tokenize(text))
        if not scores:
            return []
        m = max(scores.values())
        exp = {k: math.exp(v - m) for k, v in scores.items()}  # softmax (тұрақты түрде)
        total = sum(exp.values())
        return sorted(((k, v / total) for k, v in exp.items()), key=lambda kv: -kv[1])

    def predict(self, text: str) -> str | None:
        proba = self.predict_proba(text)
        return proba[0][0] if proba else None

    def explain(self, text: str, label: str, k: int = 5) -> list[tuple[str, float]]:
        """Шешімге ең көп әсер еткен сөздер."""
        others = [c for c in self.class_docs if c != label]
        contrib = {}
        for t in set(tokenize(text)):
            if t not in self.vocab:
                continue
            own = self._log_word(t, label)
            rest = sum(self._log_word(t, c) for c in others) / len(others) if others else 0
            contrib[t] = own - rest
        return sorted(((w, round(v, 2)) for w, v in contrib.items() if v > 0),
                      key=lambda kv: -kv[1])[:k]


# ---------- Бастапқы білім (деректер аз болғанда да жұмыс істеуі үшін) ----------

SEED_CATEGORY = {
    "Электроника": ["проектор қосылмайды", "компьютер іске қосылмайды", "монитор жыпылықтайды",
                    "экран көрсетпейді", "динамик дыбыс жоқ", "принтер басып шығармайды",
                    "пернетақта істемейді", "тышқан сынған", "ноутбуктың зарядтағышы істемейді", "кескін бұлыңғыр"],
    "Жиһаз": ["парта сынған", "орындық сынған шайқалады", "тақта маркер өшпейді", "шкаф есігі ашылмайды",
              "үстелдің аяғы сынған", "орындықтың арқасы сынған", "тақта бетінде сызат"],
    "Электр": ["розетка істемейді ток жоқ", "шам жанбайды", "ажыратқыш ұшқын", "сым ашық қалған",
               "жарық сөніп қалды", "розеткадан иіс шығады", "лампалар жыпылықтап тұр"],
    "Сантехника": ["радиатор жылытпайды суық", "радиатордан су ағады", "кран ағып тұр",
                   "раковина бітелген", "құбыр жарылған", "батарея салқын"],
    "Терезе/Есік": ["терезе жабылмайды", "есік құлпы бұзылған", "әйнек жарылған", "терезе тұтқасы сынған",
                    "есік ашылмайды", "жел кіреді терезеден"],
    "Желі": ["wi-fi жоқ", "интернет баяу", "желі ұстамайды", "роутер істемейді", "желі кабелі зақымдалған",
             "wifi қосылмайды"],
    "Басқа": ["кондиционер шулайды", "кондиционер суытпайды", "жалюзи сынған", "иіс бар", "еден сынған",
              "қабырға бояуы түскен"],
}
# Университеттерде өтінімдер жиі орыс тілі араласып жазылады — жалпы орыс сөздерін де қосамыз
SEED_CATEGORY_RU = {
    "Электроника": ["проектор не показывает", "компьютер не загружается", "экран монитора", "нет звука колонки"],
    "Жиһаз": ["сломалась парта", "шатается стул", "шкаф", "доска поцарапана"],
    "Электр": ["нет света", "розетка не дает ток", "лампа перегорела", "выключатель"],
    "Сантехника": ["холодная батарея", "кран капает", "труба протекает", "нет отопления"],
    "Терезе/Есік": ["окно не открывается", "замок двери сломан", "треснуло стекло"],
    "Желі": ["пропал интернет", "wifi не подключается", "сеть"],
    "Басқа": ["шумный кондиционер", "жалюзи сломаны", "пол"],
}
for _cat, _phrases in SEED_CATEGORY_RU.items():
    SEED_CATEGORY[_cat] = SEED_CATEGORY[_cat] + _phrases
SEED_PRIORITY = {
    "critical": ["ұшқын шығарады қауіпті", "су ағады шұғыл", "өрт иісі", "ток соғады", "сым ашық қауіпті",
                 "құбыр жарылған су", "түтін шығып тұр", "күйік иісі", "су тасқыны еденде су",
                 "искра опасно", "течет вода", "запах гари дым", "бьет током"],
    "high": ["істемейді сабақ өтпейді", "қосылмайды мүлде", "есік жабылмайды", "суық жылытпайды",
             "орындық сынған құлап кетуі мүмкін", "әйнек жарылған", "құлпы бұзылған жабу мүмкін емес",
             "мүлде жоқ", "жүктелмейді", "не работает совсем", "не включается", "сломан", "разбито",
             "не закрывается", "холодно"],
    "medium": ["жыпылықтайды", "баяу", "шайқалады", "жартылай істейді", "ыстық", "бұлыңғыр",
               "кейде үзіледі", "тұтқасы сынған", "бітелген", "тамшылап", "медленно", "мигает",
               "иногда", "жарық жоқ розетка"],
    "low": ["шулайды", "сызат", "маркер өшпейді", "бояуы түскен", "жалюзидің бауы үзілді", "кішкене",
            "дыбыс жоқ", "тартпасы", "перде", "шумит", "царапина", "немного"],
}


def train_models(examples: list[dict]) -> dict:
    """examples: [{"text", "category", "priority"}] — базадағы өтінімдер.
    Бастапқы біліммен біріктіріп, екі модель үйретеді."""
    cat_texts, cat_labels, pr_texts, pr_labels = [], [], [], []
    for label, phrases in SEED_CATEGORY.items():
        cat_texts += phrases
        cat_labels += [label] * len(phrases)
    for label, phrases in SEED_PRIORITY.items():
        pr_texts += phrases
        pr_labels += [label] * len(phrases)
    for e in examples:
        if e.get("category"):
            cat_texts.append(e["text"])
            cat_labels.append(e["category"])
        if e.get("priority"):
            pr_texts.append(e["text"])
            pr_labels.append(e["priority"])
    return {
        "category": NaiveBayes().fit(cat_texts, cat_labels),
        "priority": NaiveBayes().fit(pr_texts, pr_labels),
        "trained_on": len(examples),
    }


def cross_validate(texts: list[str], labels: list[str], folds: int = 5, seed: int = 42) -> float:
    """k-fold кросс-валидация: модельді бір бөлігінде үйретіп, қалғанында тексереміз."""
    idx = list(range(len(texts)))
    random.Random(seed).shuffle(idx)  # nosec B311 — безендіру/ЖИ үшін, криптография емес
    if len(idx) < folds:
        return 0.0
    correct = 0
    for f in range(folds):
        test = set(idx[f::folds])
        model = NaiveBayes().fit([texts[i] for i in idx if i not in test],
                                 [labels[i] for i in idx if i not in test])
        correct += sum(model.predict(texts[i]) == labels[i] for i in test)
    return round(correct / len(texts), 3)


LOW_CONFIDENCE = 0.45
PRIORITY_KZ = {"low": "төмен", "medium": "орташа", "high": "жоғары", "critical": "шұғыл"}


def classify(models: dict, text: str) -> dict:
    cat = models["category"].predict_proba(text)
    pr = models["priority"].predict_proba(text)
    if not tokenize(text) or not cat:
        return {"ok": False, "message": "Мәтін тым қысқа — ЖИ талдай алмады"}
    cat_label, cat_p = cat[0]
    pr_label, pr_p = pr[0]
    words = models["category"].explain(text, cat_label)
    pr_words = models["priority"].explain(text, pr_label, k=3)
    confident = cat_p >= LOW_CONFIDENCE
    explanation = (
        f"«{cat_label}» санаты таңдалды, себебі мәтінде "
        + (", ".join(f"«{w}…»" for w, _ in words) if words else "осы санатқа тән сөздер")
        + f" кездеседі (сенімділік {cat_p:.0%}). "
        + f"Басымдық — {PRIORITY_KZ.get(pr_label, pr_label)} ({pr_p:.0%})."
        + ("" if confident else " Сенімділік төмен — санатты қолмен тексеріңіз.")
    )
    return {
        "ok": True,
        "category": {"name": cat_label, "confidence": round(cat_p, 3)},
        "priority": {"value": pr_label, "confidence": round(pr_p, 3)},
        "alternatives": [{"name": n, "confidence": round(p, 3)} for n, p in cat[1:3]],
        "keywords": [{"word": w, "weight": v} for w, v in words],
        "priority_keywords": [{"word": w, "weight": v} for w, v in pr_words],
        "confident": confident,
        "explanation": explanation,
        "trained_on": models["trained_on"],
    }


# ---------- Болжау: сызықтық регрессия ----------

def linear_forecast(values: list[float]) -> dict:
    """y = a + b·t (ең кіші квадраттар). Келесі нүктені және қателік шамасын қайтарады."""
    n = len(values)
    if n < 3:
        return {"next": float(values[-1]) if values else 0.0, "slope": 0.0, "error": 0.0}
    ts = list(range(n))
    mt, my = sum(ts) / n, sum(values) / n
    b = sum((t - mt) * (y - my) for t, y in zip(ts, values)) / sum((t - mt) ** 2 for t in ts)
    a = my - b * mt
    residuals = [y - (a + b * t) for t, y in zip(ts, values)]
    error = math.sqrt(sum(r * r for r in residuals) / max(n - 2, 1))
    return {"next": round(max(a + b * n, 0), 1), "slope": round(b, 3), "error": round(error, 1)}


def next_month_label(last: str) -> str:
    y, m = map(int, last.split("-"))
    return f"{y + (m == 12)}-{1 if m == 12 else m + 1:02d}"


# ---------- Ұсыныстар ----------

def recommendations(issues: list, now: datetime | None = None) -> list[dict]:
    """issues — Issue ORM нысандары (room, item, category жүктелген)."""
    now = now or datetime.now(timezone.utc)
    recs = []

    # 1. Соңғы 90 күнде жиі бұзылатын аудиториялар
    recent = [i for i in issues if i.created_at >= now - timedelta(days=90)]
    per_room = Counter(f"{i.room.building.name} · {i.room.number}" for i in recent)
    for room, n in per_room.most_common(3):
        if n >= 3:
            recs.append({"severity": "high", "title": f"{room}: профилактикалық тексеру",
                         "reason": f"Соңғы 90 күнде {n} ақау тіркелген — орташадан жоғары."})

    # 2. Қайта-қайта сынатын заттар
    per_item = Counter(i.item_id for i in issues if i.item_id)
    for item_id, n in per_item.most_common(5):
        if n < 2:
            break
        item = next(i.item for i in issues if i.item_id == item_id)
        age = None
        if item.purchase_date:
            age = (now.date() - item.purchase_date).days / 365
        place = next(f"{i.room.building.name} · {i.room.number}" for i in issues if i.item_id == item_id)
        if age and age >= 5:
            recs.append({"severity": "medium", "title": f"«{item.name}» ({place}) — ауыстыру ұсынылады",
                         "reason": f"{n} рет сынған, жасы {age:.0f} жыл. Жөндеуден гөрі жаңасы тиімді болуы мүмкін."})
        else:
            recs.append({"severity": "medium", "title": f"«{item.name}» ({place}) — кепілдікті тексеру",
                         "reason": f"{n} рет сынған, бірақ әлі жаңа ({age:.1f} жыл)." if age is not None
                         else f"{n} рет сынған."})

    # 3. Ұзақ жатқан шұғыл өтінімдер
    stale = [i for i in issues if i.status in ("new", "in_progress") and i.priority in ("high", "critical")
             and i.created_at <= now - timedelta(hours=48)]
    if stale:
        recs.append({"severity": "high", "title": f"{len(stale)} шұғыл өтінім 48 сағаттан астам жатыр",
                     "reason": "Жоғары/шұғыл басымдықтағы өтінімдер ұзақ шешілмеген: "
                               + ", ".join(f"№{i.id}" for i in stale[:5])})

    # 4. Ең ұзақ жөнделетін санат
    hours = defaultdict(list)
    for i in issues:
        if i.resolved_at and i.category:
            hours[i.category.name].append((i.resolved_at - i.created_at).total_seconds() / 3600)
    if hours:
        name, vals = max(hours.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))
        avg = sum(vals) / len(vals)
        recs.append({"severity": "low", "title": f"«{name}» үшін қосалқы бөлшектер қорын жасау",
                     "reason": f"Бұл санаттағы ақаулар орта есеппен {avg:.0f} сағатта жөнделеді — ең ұзақ."})
    return recs


LIMITATIONS = [
    "Модель тек жүйедегі өтінімдер мен бастапқы мысалдардан үйренеді — деректер аз болса, қателесуі мүмкін.",
    "Қазақ тілінің жалғаулары қарапайым тәсілмен (сөздің алғашқы 6 әрпі) өңделеді.",
    "Бұрын кездеспеген сөздер есепке алынбайды; өте қысқа мәтінде сенімділік төмен болады.",
    "Болжам сызықтық трендке негізделген — маусымдық өзгерістерді (қыс, каникул) толық ескермейді.",
    "ЖИ тек ұсыныс береді — соңғы шешімді әрқашан адам қабылдайды.",
]
