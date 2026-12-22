"""Arabic/English text normalisation + the small bilingual glossary used for cross-language search.

Why a glossary and not embeddings? It is deterministic, explainable to judges, needs no model download,
and works offline. It is the part to swap for a multilingual embedding model later (see docs/architecture.md).
"""
import re
import unicodedata

_DIAC = re.compile("[\u064B-\u0652\u0640]")           # harakat + tatweel
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_TOKEN = re.compile(r"[\w]+", re.UNICODE)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower().translate(_AR_DIGITS)
    s = _DIAC.sub("", s)
    s = re.sub("[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ئ", "ي").replace("ؤ", "و")
    return s


def stem(t: str) -> str:
    if re.match(r"[a-z0-9]", t):                       # English: plural only
        if t.endswith("ies") and len(t) > 4: return t[:-3] + "y"
        if t.endswith("s") and not t.endswith("ss") and len(t) > 3: return t[:-1]
        return t
    for p in ("وبال", "وال", "بال", "كال", "فال", "لل", "ال"):  # Arabic: strip "the" + common clitics
        if t.startswith(p) and len(t) - len(p) >= 3:
            t = t[len(p):]
            break
    if t.endswith("ات") and len(t) > 4: t = t[:-2]
    return t


def tokens(s: str):
    return [stem(t) for t in _TOKEN.findall(norm(s))]


# Equivalent terms (EN + AR). Every form is run through norm()+stem() when loaded.
_GROUPS = [
    "procurement purchase purchasing buy المشتريات الشراء شراء مشتريات",
    "procedure procedures process اجراء اجراءات",
    "policy policies سياسه سياسات",
    "guideline guidelines guide دليل",
    "approved approval معتمد اعتماد",
    "training train trainee trainees internship تدريب متدرب متدربين التدريب",
    "report reports تقرير تقارير",
    "partner partners partnership شريك شركاء شراكه الشراكه",
    "agreement agreements agreed agree memorandum mou اتفاق اتفاقيه اتفقنا مذكره تفاهم",
    "meeting meetings اجتماع اجتماعات",
    "minutes محضر محاضر",
    "decision decisions قرار قرارات",
    "security امن",
    "information معلومات",
    "leave vacation اجازه اجازات",
    "attendance دوام حضور",
    "maintenance صيانه",
    "equipment معدات",
    "curriculum curricula manual مناهج منهج",
    "review مراجعه",
    "retention حفظ",
    "quality جوده",
    "salary salaries راتب رواتب",
    "disciplinary انضباط انضباطيه",
    "tender tenders bid bidder bidders عطاء عطاءات مناقصه",
    "budget موازنه",
    "correspondence مراسلات",
    "letter letters كتاب رساله",
    "workshop workshops ورشه ورش",
    "solar شمسيه الشمسيه",
    "automotive car cars سيارات",
    "logistics لوجستيات اللوجستيه",
    "mechatronics ميكاترونكس",
    "welding لحام",
    "electrical كهربائيه",
    "student students طلاب طالب",
    "enrolment enrollment admission قبول",
    "conference مؤتمر",
    "circular circulars تعميم تعاميم",
    "inspection inspections فحص تفتيش",
    "certificate certificates شهاده شهادات",
    "instructor instructors مدرب مدربين",
    "intake دفعه",
    "evaluation evaluate تقييم",
    "supplier vendor vendors مورد موردين",
    "al-noor alnoor noor النور",
    "jordan valley solar وادي الاردن",
    "petra البتراء",
    "red sea البحر الاحمر",
    "scanned scan ممسوح مسح",
    "hr human resources الموارد البشريه",
    "finance financial مالي ماليه الماليه",
]
CONCEPT = {}      # stemmed token -> concept id
MEMBERS = {}      # concept id -> set of stemmed members
for i, g in enumerate(_GROUPS):
    forms = {t for w in g.split() for t in tokens(w)}
    MEMBERS[i] = forms
    for t in forms:
        CONCEPT.setdefault(t, i)

# Words that shape the question but are not search terms.
STOP = set(map(stem, norm("""what was is are were the a an of for to in on at with and or by from about which where who how when do does did
 please find show me tell give get list all any this that these those be been has have had should it its there their our
 ما ماذا هو هي هل اين من في على الى عن مع و او التي الذي الذين كان كانت تم كيف متى لماذا هذا هذه ذلك تلك لي لنا اعطني اعرض ابحث جد
 سنه وثيقه وثائق""").split()))
LATEST = set(map(stem, norm("latest newest current most recent احدث اخير حالي الحالي الاخير").split()))
APPROVED_W = set(tokens("approved معتمد المعتمد"))
AGREE_W = MEMBERS[CONCEPT[stem("agreed")]]
FOLLOW_EN = ("follow-up", "follow up", "followup", "pending", "awaiting", "overdue", "need follow", "needs follow", "unanswered")
FOLLOW_AR = ("متابعه", "معلق", "قيد الانتظار", "بحاجه الى")
FILE_EN = ("where should", "filed", "file this", "filing")
FILE_AR = ("اين يجب", "حفظ", "ارشفه", "تصنيف")


def query_concepts(q: str):
    """Return (concept keys, intents). A concept key is either a glossary concept id or a raw stemmed token."""
    toks = tokens(q)
    nq = norm(q)
    intents = {
        "latest": any(t in LATEST for t in toks),
        "approved": any(t in APPROVED_W for t in toks),
        "agree": any(t in AGREE_W and t in {stem("agreed"), stem("agree"), *tokens("اتفاق اتفقنا")} for t in toks),
        "followup": any(k in nq for k in FOLLOW_EN) or any(k in nq for k in FOLLOW_AR),
        "filing": any(k in nq for k in FILE_EN) or any(k in nq for k in FILE_AR),
    }
    skip = LATEST | APPROVED_W
    keys, seen = [], set()
    for t in toks:
        if t in STOP or t in skip or len(t) < 2:
            continue
        k = ("c", CONCEPT[t]) if t in CONCEPT else ("t", t)
        if k not in seen:
            seen.add(k); keys.append(k)
    return keys, intents


def key_members(k):
    return MEMBERS[k[1]] if k[0] == "c" else {k[1]}
