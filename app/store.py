"""Loads the manifest + source files, and enforces access control.

can_view() is the ONLY permission check. Every search/read path goes through Store.visible(),
so restricted records are removed before ranking, counting, snippets or citations are built.
"""
import csv
import json
from pathlib import Path

from .textproc import tokens

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SRC = DATA / "sources"


def read_source(path: Path) -> str:
    if path.suffix == ".pdf":
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    return path.read_text(encoding="utf-8")


class Doc:
    def __init__(self, row):
        self.__dict__.update(row)
        self.scanned = row["scanned"] == "yes"
        self.text = ""
        self.tf = {}
        self.length = 0

    def title(self, lang):  # display title in the user's language
        return self.title_ar if lang == "ar" else self.title_en

    def public(self, lang="en"):
        return {"id": self.id, "title": self.title(lang), "title_en": self.title_en, "title_ar": self.title_ar, "source": self.source, "path": self.path,
                "status": self.status, "version": self.version, "date": self.date, "lang": self.lang, "series": self.series}


class Store:
    def __init__(self, data=DATA):
        self.data = Path(data)
        self.users = json.loads((self.data / "users.json").read_text(encoding="utf-8"))
        self.partners = json.loads((self.data / "partners.json").read_text(encoding="utf-8"))
        self.docs = {}
        with open(self.data / "manifest.csv", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                d = Doc(row)
                if d.scanned:
                    d.text = ""                            # OCR not run yet: text unavailable, flagged unreliable
                else:
                    d.text = read_source(self.data / "sources" / d.path)
                # Index the document's OWN language only (title in its language + body) so that
                # cross-language retrieval really depends on the glossary, not on bilingual metadata.
                own_title = d.title_ar if d.lang == "ar" else d.title_en
                toks = tokens(own_title) * 3 + tokens(d.text)
                for t in toks:
                    d.tf[t] = d.tf.get(t, 0) + 1
                d.length = len(toks)
                self.docs[d.id] = d

    # ---- the single permission rule
    def can_view(self, user: str, d: Doc) -> bool:
        roles = set(self.users.get(user, {}).get("roles", []))
        if d.access == "public":
            return "public" in roles
        if d.access == "internal":
            return "internal" in roles
        if d.access == "restricted":
            return bool(roles & set(d.allowed_roles.split(",")))
        return False

    def visible(self, user: str):
        return [d for d in self.docs.values() if self.can_view(user, d)]

    def get(self, user: str, doc_id: str):
        """Returns the doc or None. Denied and non-existent look identical to the caller."""
        d = self.docs.get(doc_id)
        return d if d and self.can_view(user, d) else None
