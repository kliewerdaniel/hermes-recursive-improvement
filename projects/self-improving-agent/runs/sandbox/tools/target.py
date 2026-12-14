
import json

class Target:
    def __init__(self):
        self.calls = []
        self.cache = {}

    def run_workflow(self, steps, tools):
        results = []
        ok = True
        for step in steps:
            name = step["tool"]
            args = step.get("args", {})
            key = (name, json.dumps(args, sort_keys=True, separators=(",", ":")))
            if key in self.cache:
                results.append(self.cache[key])
                self.calls.append({"tool": name, "args": args, "ok": True, "cached": True})
                continue
            attempts = 0
            while True:
                attempts += 1
                try:
                    out = tools[name](args)
                    self.cache[key] = out
                    results.append(out)
                    self.calls.append({"tool": name, "args": args, "ok": True,
                                       "attempts": attempts})
                    break
                except Exception as exc:
                    transient = isinstance(exc, RuntimeError) and "transient" in str(exc).lower()
                    self.calls.append({"tool": name, "args": args, "ok": False,
                                       "error": str(exc), "attempts": attempts})
                    if transient and attempts < 3:
                        continue
                    results.append({"error": str(exc)})
                    ok = False
                    break
        return {"results": results, "success": ok, "calls": self.calls}
