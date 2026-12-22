import json
import time
from pathlib import Path

from .store import DATA


class Audit:
    def __init__(self, path=None):
        self.path = Path(path or DATA / "audit.jsonl")

    def log(self, **rec):
        rec["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def read(self, n=50):
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines()][-n:]
