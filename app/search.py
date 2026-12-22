import math
from .store import Store
from .textproc import key_members, query_concepts, tokens

K1, B = 1.5, 0.75


def _rank(docs, keys):
    """BM25 over concept groups. Statistics (idf, avg length) use ONLY the documents the user may see."""
    n = len(docs)
    if not n or not keys:
        return []
    avg = sum(d.length for d in docs) / n or 1
    out = []
    idf = {}
    for k in keys:
        m = key_members(k)
        df = sum(1 for d in docs if any(t in d.tf for t in m))
        idf[k] = math.log(1 + (n - df + 0.5) / (df + 0.5))
    for d in docs:
        score, hit = 0.0, 0
        for k in keys:
            tf = sum(d.tf.get(t, 0) for t in key_members(k))
            if tf:
                hit += 1
                score += idf[k] * tf * (K1 + 1) / (tf + K1 * (1 - B + B * d.length / avg))
        score *= {"approved": 1.15, "superseded": 0.9}.get(d.status, 1.0)   # prefer current, approved records
        if hit:
            out.append((score, hit / len(keys), d))
    out.sort(key=lambda x: (-x[0], x[2].id))
    return out


def snippet(d, keys, width=220):
    members = set().union(*[key_members(k) for k in keys]) if keys else set()
    best, best_n = "", 0
    for line in d.text.splitlines():
        n = sum(1 for t in tokens(line) if t in members)
        if n > best_n:
            best, best_n = line.strip(), n
    if len(best) < 40:                                      # header-ish line: use the body paragraph instead
        from .answer import gist
        best = gist(d) or best
    return best[:width]


def search(store: Store, user: str, query: str, limit=5):
    keys, intents = query_concepts(query)
    visible = store.visible(user)                           # <-- permission filter happens first
    ranked = _rank(visible, keys)
    need = max(1, math.ceil(0.6 * len(keys)))
    hits = [(s, c, d) for s, c, d in ranked if round(c * len(keys)) >= need]
    return {"keys": keys, "intents": intents,
            "hits": [{"score": round(s, 3), "coverage": round(c, 2), "doc": d, "snippet": snippet(d, keys)} for s, c, d in hits[:limit]],
            "total": len(hits)}


def blocked_probe(store: Store, user: str, query: str):
    """AUDIT ONLY: how many records the user is NOT allowed to see would have matched. Never returned to the user."""
    keys, _ = query_concepts(query)
    hidden = [d for d in store.docs.values() if not store.can_view(user, d)]
    need = max(1, math.ceil(0.6 * len(keys)))
    return [d.id for s, c, d in _rank(hidden, keys) if round(c * len(keys)) >= need]
