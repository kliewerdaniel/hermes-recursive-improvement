
import json

class Target:
    def __init__(self):
        self.calls = []

    def run_workflow(self, steps, tools):
        results = []
        ok = True
        for step in steps:
            name = step["tool"]
            args = step.get("args", {})
            try:
                out = tools[name](args)
                results.append(out)
                self.calls.append({"tool": name, "args": args, "ok": True})
            except Exception as exc:
                results.append({"error": str(exc)})
                self.calls.append({"tool": name, "args": args, "ok": False, "error": str(exc)})
                ok = False
                break
        return {"results": results, "success": ok, "calls": self.calls}
