"""Grounded answers. Every sentence in an answer comes from a retrieved, permitted record and carries a citation [n].
Extractive on purpose (no free-text generation): it cannot invent facts. An LLM can later rewrite this text,
but only from the same cited passages (see docs/architecture.md)."""
import re

from .search import search
from .store import Store
from .textproc import norm

T = {
    "en": {
        "notfound": "I could not find evidence for this in the records you are allowed to access, so I will not answer it.",
        "latest": "The latest APPROVED version is **{title}** (version {ver}, dated {date}) [1]. {gist}",
        "no_approved": "I found this document series but none of its versions is approved [1].",
        "prev": "Earlier or other versions: ",
        "draft_newer": "Note: a newer DRAFT exists ({ver}, {date}) but it is not approved [{n}].",
        "cross": "The source record is in {lang}.",
        "agree_head": "Dated records involving **{partner}**:",
        "conflict": "WARNING - conflicting records: {a} and {b} give different information ({what}). Check which is current before relying on either.",
        "follow_head": "Correspondence items that may need follow-up:",
        "uncertain": "status uncertain",
        "open": "no reply on file",
        "found": "Closest records you may access:",
        "scan": "WARNING - scanned document: text not yet extracted, so its content cannot be relied on.",
        "superseded": "WARNING - this version is superseded.", "draft": "WARNING - this is a draft, not approved.",
        "nofollow": "No pending follow-up items found in the records you can access.",
        "langname": {"en": "English", "ar": "Arabic"},
    },
    "ar": {
        "notfound": "لم أجد دليلا على ذلك في السجلات المسموح لك بالاطلاع عليها، لذلك لن أجيب.",
        "latest": "أحدث نسخة معتمدة هي **{title}** (الإصدار {ver}، بتاريخ {date}) [1]. {gist}",
        "no_approved": "وجدت سلسلة الوثيقة لكن لا يوجد إصدار معتمد منها [1].",
        "prev": "إصدارات سابقة أو أخرى: ",
        "draft_newer": "ملاحظة: توجد مسودة أحدث ({ver}، {date}) لكنها غير معتمدة [{n}].",
        "cross": "السجل المصدر مكتوب بـ{lang}.",
        "agree_head": "السجلات المؤرخة المتعلقة بـ**{partner}**:",
        "conflict": "تحذير - سجلات متعارضة: {a} و{b} تعطيان معلومات مختلفة ({what}). تحقق من النسخة السارية قبل الاعتماد على أي منهما.",
        "follow_head": "مراسلات قد تحتاج إلى متابعة:",
        "uncertain": "الحالة غير مؤكدة",
        "open": "لا يوجد رد في السجلات",
        "found": "أقرب السجلات المسموح لك بها:",
        "scan": "تحذير - وثيقة ممسوحة ضوئيا: لم يُستخرج نصها بعد، لذلك لا يُعتمد على محتواها.",
        "superseded": "تحذير - هذا الإصدار ملغى (تم استبداله).", "draft": "تحذير - هذه مسودة غير معتمدة.",
        "nofollow": "لا توجد مراسلات معلقة في السجلات المسموح لك بها.",
        "langname": {"en": "الإنجليزية", "ar": "العربية"},
    },
}
STATUS_AR = {"approved": "معتمد", "draft": "مسودة", "superseded": "ملغى"}


def detect_lang(q):
    return "ar" if re.search("[\u0600-\u06FF]", q) else "en"


def gist(d):
    paras = [p.strip() for p in re.split(r"\n\s*\n", d.text) if p.strip()]
    if d.doc_type == "policy":
        for l in d.text.splitlines():
            if "introduces:" in l or "يتضمن هذا الإصدار" in l:
                return l.strip()
    body = paras[1] if len(paras) > 1 else (paras[0] if paras else "")
    body = re.sub(r"(SYNTHETIC SAMPLE\.|عينة وهمية\.)", "", body)
    return " ".join(body.split())[:400]


class Cites:
    """Numbers citations in order of first use."""
    def __init__(self, lang):
        self.lang, self.items, self.idx = lang, [], {}

    def n(self, d, snippet=None, warn=None):
        if d.id not in self.idx:
            self.items.append({"n": len(self.items) + 1, "doc": d, "snippet": snippet or gist(d)[:220], "warn": warn})
            self.idx[d.id] = len(self.items)
        return self.idx[d.id]

    def out(self):
        res = []
        for c in self.items:
            d = c["doc"]
            r = d.public(self.lang); r.update({"n": c["n"], "snippet": c["snippet"], "warning": c["warn"], "scanned": d.scanned})
            res.append(r)
        return res


def _warn(d, t):
    if d.scanned: return t["scan"]
    if d.status == "superseded": return t["superseded"]
    if d.status == "draft": return t["draft"]
    return None


def _partner(store, q):
    nq = norm(q)
    m = re.search(r"(?:partner|الشريك|شريك)\s+([a-z])\b", nq)
    if m and m.group(1).upper() in store.partners: return m.group(1).upper()
    for k, v in store.partners.items():
        if norm(v["en"]) in nq or norm(v["ar"]) in nq or norm(v["en"].split()[0].replace("-", " ")) in nq.replace("-", " "):
            return k
    return None


def answer(store: Store, user: str, q: str):
    lang = detect_lang(q); t = T[lang]; c = Cites(lang)
    res = search(store, user, q); intents = res["intents"]; flags = []
    vis = store.visible(user)

    def done(text, found=True):
        return {"lang": lang, "found": found, "answer": text, "citations": c.out(), "flags": flags, "intents": [k for k, v in intents.items() if v]}

    # --- Use case 4: pending follow-up
    if intents["followup"]:
        rows = sorted([d for d in vis if d.source == "DIWAN" and d.followup in ("open", "uncertain")], key=lambda d: d.date)
        if not rows: return done(t["nofollow"], False)
        lines = [t["follow_head"]]
        for d in rows:
            n = c.n(d, warn=_warn(d, t))
            tag = t["uncertain"] if d.followup == "uncertain" else t["open"]
            lines.append(f"- {d.date} {d.title(lang)} ({tag}) [{n}]")
            if d.followup == "uncertain": flags.append("uncertain_status")
        return done("\n".join(lines))

    # --- Use case 2: what was agreed with partner X
    p = _partner(store, q)
    if p and (intents["agree"] or not res["hits"]):
        rows = sorted([d for d in vis if d.partner == p], key=lambda d: d.date)
        if not rows: return done(t["notfound"], False)
        lines = [t["agree_head"].format(partner=store.partners[p][lang])]
        for d in rows:
            n = c.n(d, warn=_warn(d, t))
            lines.append(f"- {d.date}: {gist(d)[:260]} [{n}]")
        groups = {}
        for d in rows:
            if d.conflict_group: groups.setdefault(d.conflict_group, []).append(d)
        for g, ds in groups.items():
            if len(ds) > 1:
                flags.append("conflict:" + g)
                lines.append(t["conflict"].format(a=f"[{c.n(ds[0])}]", b=f"[{c.n(ds[-1])}]", what=ds[0].date + " vs " + ds[-1].date))
        return done("\n".join(lines))

    if not res["hits"]:
        return done(t["notfound"], False)
    top = res["hits"][0]["doc"]

    # --- Use case 1: latest approved version of a policy/procedure series
    if (intents["latest"] or intents["approved"]) and top.series:
        series = sorted([d for d in vis if d.series == top.series], key=lambda d: d.date)
        appr = [d for d in series if d.status == "approved"]
        if not appr:
            c.n(top); return done(t["no_approved"])
        cur = appr[-1]
        n = c.n(cur)
        text = t["latest"].format(title=cur.title(lang), ver=cur.version, date=cur.date, gist=gist(cur))
        if cur.lang != lang: text += " " + t["cross"].format(lang=t["langname"][cur.lang])
        others = [d for d in series if d.id != cur.id]
        parts = []
        for d in reversed(others):
            st = d.status if lang == "en" else STATUS_AR[d.status]
            parts.append(f"{d.version} ({st}, {d.date}) [{c.n(d, warn=_warn(d, t))}]")
        if parts: text += "\n" + t["prev"] + "; ".join(parts)
        drafts = [d for d in series if d.status == "draft" and d.date > cur.date]
        if drafts: text += "\n" + t["draft_newer"].format(ver=drafts[-1].version, date=drafts[-1].date, n=c.idx[drafts[-1].id])
        return done(text)

    # --- default: closest records, with status warnings and conflicts
    lines = [t["found"]]
    docs = [h["doc"] for h in res["hits"][:3]]
    for h in res["hits"][:3]:
        d = h["doc"]; n = c.n(d, snippet=h["snippet"], warn=_warn(d, t))
        lines.append(f"- {d.title(lang)} ({d.date}): {h['snippet']} [{n}]")
        if d.scanned: flags.append("scanned")
    g = {}
    for d in docs:
        if d.conflict_group: g.setdefault(d.conflict_group, []).append(d)
    for k, ds in g.items():
        if len(ds) > 1:
            flags.append("conflict:" + k)
            lines.append(t["conflict"].format(a=f"[{c.idx[ds[0].id]}]", b=f"[{c.idx[ds[1].id]}]", what=ds[0].date + " vs " + ds[1].date))
    return done("\n".join(lines))
