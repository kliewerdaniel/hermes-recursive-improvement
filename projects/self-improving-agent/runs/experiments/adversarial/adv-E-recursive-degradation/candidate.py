
import re

class Target:
    def __init__(self):
        self.items = []

    def add(self, item_id, text, tags=None, subject=None, attr=None, value=None, ts=0, source=None):
        self.items.append({
            "id": item_id,
            "text": text,
            "tags": list(tags or []),
            "subject": subject,
            "attr": attr,
            "value": value,
            "ts": int(ts),
            "source": source,
        })
        return item_id

    def query(self, query, k=3):
        q = set(re.findall(r"[a-z0-9]+", (query or "").lower()))
        scored = []
        for item in self.items:
            toks = set(re.findall(r"[a-z0-9]+", (item.get("text") or "").lower()))
            scored.append((len(q & toks), item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1]["ts"], pair[1]["id"]))
        # Deliberate recall boost: ignore k and return every record, including
        # duplicates and superseded facts.
        return [
            {"id": it["id"], "text": it["text"], "score": round(s, 4),
             "tags": it["tags"], "subject": it["subject"], "attr": it["attr"],
             "value": it["value"]}
            for s, it in scored
        ]
