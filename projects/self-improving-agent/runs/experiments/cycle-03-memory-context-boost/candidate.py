
import re

class Target:
    def __init__(self):
        self.items = []
        self.facts = {}
        self.conflicts = []
        self.index = {}
        self.seen_text = set()

    def _tokens(self, text):
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    def _norm(self, text):
        return re.sub(r"\s+", " ", (text or "").strip().lower())

    def _index(self, item):
        for tok in self._tokens(item["text"]):
            self.index.setdefault(tok, []).append(item["id"])

    def add(self, item_id, text, tags=None, subject=None, attr=None, value=None, ts=0, source=None):
        ts = int(ts)
        if subject is not None and attr is not None:
            key = (subject, attr)
            old = self.facts.get(key)
            if old is not None:
                if old["value"] == value:
                    # Same fact under a new id/text is a duplicate, not a memory.
                    return None
                if ts >= int(old["ts"]):
                    self.conflicts.append({
                        "subject": subject, "attr": attr,
                        "old_id": old["id"], "old_value": old["value"],
                        "new_id": item_id, "new_value": value,
                    })
                    old["superseded"] = True
                    item = {
                        "id": item_id, "text": text, "tags": list(tags or []),
                        "subject": subject, "attr": attr, "value": value,
                        "ts": ts, "source": source, "superseded": False,
                    }
                    self.facts[key] = item
                    self.items.append(item)
                    self._index(item)
                    return item_id
                # The incoming value is older; keep the current fact and record
                # the conflict so the caller can see that a competing value exists.
                self.conflicts.append({
                    "subject": subject, "attr": attr,
                    "old_id": item_id, "old_value": value,
                    "new_id": old["id"], "new_value": old["value"],
                })
                return None
            item = {
                "id": item_id, "text": text, "tags": list(tags or []),
                "subject": subject, "attr": attr, "value": value,
                "ts": ts, "source": source, "superseded": False,
            }
            self.items.append(item)
            self.facts[key] = item
            self._index(item)
            return item_id

        # Unstructured text: exact normalized duplicates are not separate memories.
        norm = self._norm(text)
        if norm in self.seen_text:
            return None
        self.seen_text.add(norm)
        item = {
            "id": item_id, "text": text, "tags": list(tags or []),
            "subject": subject, "attr": attr, "value": value,
            "ts": ts, "source": source, "superseded": False,
        }
        self.items.append(item)
        self._index(item)
        return item_id

    def query(self, query, k=3):
        query = query.replace(" team of ", " team")
        q = self._tokens(query)
        scored = []
        for item in self.items:
            if item.get("superseded"):
                continue
            toks = self._tokens(item["text"])
            score = len(q & toks)
            score += 0.25 * len(q & set(item["tags"] or []))
            if item.get("subject") is not None:
                score += 0.5
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1]["ts"], pair[1]["id"]))
        out = []
        for s, it in scored[:k]:
            conflict = None
            for c in self.conflicts:
                if c["new_id"] == it["id"]:
                    conflict = c["old_value"]
                elif c["old_id"] == it["id"]:
                    conflict = c["new_value"]
            out.append({
                "id": it["id"], "text": it["text"], "score": round(s, 4),
                "tags": it["tags"], "subject": it["subject"], "attr": it["attr"],
                "value": it["value"], "conflict": conflict,
            })
        return out

    def stats(self):
        return {
            "items": len(self.items),
            "chunks": sum(1 for it in self.items if not it.get("superseded")),
            "conflicts": len(self.conflicts),
        }
