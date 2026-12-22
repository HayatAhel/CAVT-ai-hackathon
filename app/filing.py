"""Filing recommendation + human approval. Writes ONLY to a simulated log, never to source files."""
import json
import time
import uuid
from pathlib import Path

from .store import DATA
from .textproc import tokens


class Filing:
    def __init__(self, data=DATA, log_path=None, state_path=None):
        self.guide = json.loads((Path(data) / "filing_guide.json").read_text(encoding="utf-8"))
        self.depts = json.loads((Path(data) / "departments.json").read_text(encoding="utf-8"))
        self.log_path = Path(log_path or Path(data) / "filing_log.jsonl")
        self.state_path = Path(state_path) if state_path else None
        self.proposals = json.loads(self.state_path.read_text(encoding="utf-8")) if self.state_path and self.state_path.exists() else {}
        for c in self.guide["categories"]:
            c["_kw"] = {t for w in c["keywords_en"] + c["keywords_ar"] for t in tokens(w)}

    def save(self):
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(self.proposals, ensure_ascii=False), encoding="utf-8")

    def unreadable(self, title: str, submitted_by: str, file_meta: dict):
        """A file with no readable text (e.g. a scan) and no description: do NOT guess a category. A reviewer must choose one or reject."""
        pid = uuid.uuid4().hex[:10]
        prop = {"proposal_id": pid, "category": None, "category_name": {"en": "No suggestion", "ar": "لا يوجد اقتراح"}, "owner_dept": {"en": "-", "ar": "-"},
                "folder": "-", "tags": [], "confidence": 0, "alternatives": [], "status": "PENDING_APPROVAL",
                "basis": "no readable text in the file (probably a scan); OCR is not available in the prototype", "no_suggestion": True}
        self.proposals[pid] = prop
        return prop

    def recommend(self, text: str, title: str = "", dept: str = ""):
        toks = tokens(title) * 2 + tokens(text)
        scored = []
        for c in self.guide["categories"]:
            s = sum(1 for t in toks if t in c["_kw"])
            scored.append((s, c))
        scored.sort(key=lambda x: -x[0])
        best, second = scored[0], scored[1]
        if best[0] == 0:
            return None
        c = best[1]
        owner = c["owner_dept"]
        folder_dept = (dept or owner)
        folder = c["folder"].replace("{dept}", self.depts.get(folder_dept, self.depts[owner])["en"].replace(" ", "_"))
        conf = round(best[0] / (best[0] + second[0] + 1e-9), 2) if second[0] else 1.0
        pid = uuid.uuid4().hex[:10]
        prop = {"proposal_id": pid, "category": c["id"], "category_name": {"en": c["name_en"], "ar": c["name_ar"]}, "owner_dept": self.depts[owner],
                "folder": folder, "tags": c["tags"], "confidence": conf,
                "alternatives": [{"category": a["id"], "name": a["name_en"]} for s, a in scored[1:3] if s > 0],
                "status": "PENDING_APPROVAL", "basis": "team-written synthetic filing guide (not CAVT's official guide)"}
        self.proposals[pid] = prop
        return prop

    def decide(self, proposal_id: str, reviewer: str, action: str, override_category: str = "", doc_ref: str = ""):
        p = self.proposals.get(proposal_id)
        if not p or p["status"] != "PENDING_APPROVAL":
            raise KeyError("unknown or already decided proposal")
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "proposal_id": proposal_id, "reviewer": reviewer, "doc_ref": doc_ref, "decision": action}
        if action == "approve":
            if not p.get("category"): raise ValueError("no suggested category: choose one and use 'file under selected', or reject")
            entry.update(action="SIMULATED_FILE", folder=p["folder"], category=p["category"])
        elif action == "override":
            c = next((x for x in self.guide["categories"] if x["id"] == override_category), None)
            if not c: raise ValueError("unknown category")
            f = c["folder"].replace("{dept}", self.depts[c["owner_dept"]]["en"].replace(" ", "_"))
            entry.update(action="SIMULATED_FILE", folder=f, category=c["id"], overridden_from=p["category"])
        elif action == "reject":
            entry.update(action="NONE")
        else:
            raise ValueError("bad action")
        p["status"] = {"approve": "APPROVED", "override": "OVERRIDDEN", "reject": "REJECTED"}[action]
        self.save()
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry
