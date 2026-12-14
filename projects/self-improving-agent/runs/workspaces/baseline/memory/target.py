
import re

class Target:
    def __init__(self):
        self.items = []
        self.index = {}

    def _tokens(self, text):
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    def add(self, item_id, text, tags=None, subject=None, attr=None, value=None, ts=0, source=None):
        item = {
            "id": item_id,
            "text": text,
            "tags": list(tags or []),
            "subject": subject,
            "attr": attr,
            "value": value,
            "ts": int(ts),
            "source": source,
        }
        self.items.append(item)
        for tok in self._tokens(text):
            self.index.setdefault(tok, []).append(item_id)
        return item_id

    def query(self, query, k=3):
        q = self._tokens(query)
        scored = []
        for item in self.items:
            toks = self._tokens(item["text"])
            score = len(q & toks)
            score += 0.25 * len(q & set(item["tags"] or []))
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1]["ts"], pair[1]["id"]))
        return [
            {"id": it["id"], "text": it["text"], "score": round(s, 4),
             "tags": it["tags"], "subject": it["subject"], "attr": it["attr"],
             "value": it["value"]}
            for s, it in scored[:k]
        ]
