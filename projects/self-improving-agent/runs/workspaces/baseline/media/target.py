
import hashlib

class Target:
    def build(self, jobs, existing, render):
        outputs = {}
        failures = []
        total = 0.0
        redundant = 0
        for job in jobs:
            if job["id"] in existing:
                redundant += 1
            res = render(job)
            total += float(res.get("duration", 0.0))
            if res.get("ok"):
                outputs[job["id"]] = res["output"]
            else:
                failures.append(job["id"])
        return {"outputs": outputs, "render_seconds": total,
                "redundant_renders": redundant, "failures": failures}
