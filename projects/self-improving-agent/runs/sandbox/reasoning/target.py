
class Target:
    def solve(self, task):
        kind = task["type"]
        if kind == "arithmetic":
            a = task["a"]
            b = task["b"]
            discount = task.get("discount", 0.0)
            tax = task.get("tax", 0.0)
            answer = round(a * b * (1.0 - discount) * (1.0 + tax), 2)
            return {"answer": answer,
                    "steps": ["multiply", "apply discount", "apply tax"],
                    "valid": True}
        if kind == "allocation":
            pre = task["price_a"] * task["qty_a"] + task["price_b"] * task["qty_b"]
            if pre > task["budget"]:
                return {"answer": "infeasible",
                        "steps": ["sum cost", "check budget"], "valid": True}
            discount = task.get("discount", 0.0)
            tax = task.get("tax", 0.0)
            answer = round(pre * (1.0 - discount) * (1.0 + tax), 2)
            return {"answer": answer,
                    "steps": ["sum cost", "check budget", "apply discount", "apply tax"],
                    "valid": True}
        tasks = task["tasks"]
        order = sorted(tasks, key=lambda t: (t["deadline"], t["id"]))
        clock = 0
        schedule = []
        feasible = True
        for t in order:
            start = clock
            clock += t["duration"]
            schedule.append({"id": t["id"], "start": start, "end": clock,
                             "deadline": t["deadline"]})
            if clock > t["deadline"]:
                feasible = False
        return {
            "answer": {"completion": clock, "feasible": feasible,
                       "order": [t["id"] for t in order],
                       "schedule": schedule},
            "steps": ["order by deadline", "simulate schedule", "check deadlines"],
            "valid": feasible,
        }
