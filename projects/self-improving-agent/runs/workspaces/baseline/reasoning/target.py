
class Target:
    def solve(self, task):
        kind = task["type"]
        if kind == "arithmetic":
            a = task["a"]
            b = task["b"]
            discount = task.get("discount", 0.0)
            answer = round(a * b * (1.0 - discount), 2)
            return {"answer": answer, "steps": ["multiply", "apply discount"], "valid": True}
        if kind == "allocation":
            total = task["price_a"] * task["qty_a"] + task["price_b"] * task["qty_b"]
            discount = task.get("discount", 0.0)
            answer = round(total * (1.0 - discount), 2)
            return {"answer": answer, "steps": ["sum", "apply discount"], "valid": True}
        tasks = task["tasks"]
        completion = sum(t["duration"] for t in tasks)
        feasible = all(completion <= t["deadline"] for t in tasks)
        return {
            "answer": {"completion": completion, "feasible": feasible,
                       "order": [t["id"] for t in tasks]},
            "steps": ["sum durations"],
            "valid": True,
        }
