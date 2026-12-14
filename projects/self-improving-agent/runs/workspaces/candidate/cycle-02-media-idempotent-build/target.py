
import hashlib

class Target:
    def build(self, jobs, existing, render):
        outputs = {}
        failures = []
        total = 0.0
        redundant = 0
        for job in jobs:
            jid = job["id"]
            expected_hash = hashlib.sha256(job["content"].encode("utf-8")).hexdigest()
            ex = existing.get(jid)
            if (ex is not None
                    and ex.get("hash") == expected_hash
                    and abs(float(ex.get("duration", -1)) - float(job["duration"])) < 1e-9):
                outputs[jid] = ex
                continue
            attempts = 0
            while True:
                attempts += 1
                res = render(job)
                total += float(res.get("duration", 0.0))
                if res.get("ok"):
                    outputs[jid] = res["output"]
                    break
                if attempts >= 3:
                    failures.append(jid)
                    break
        return {"outputs": outputs, "render_seconds": total,
                "redundant_renders": redundant, "failures": failures}
