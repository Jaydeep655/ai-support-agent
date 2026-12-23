"""Draw the README chart from evals/results.json: pip install matplotlib, python evals/chart.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
s = json.loads((HERE / "results.json").read_text(encoding="utf-8"))["summary"]
cats = sorted(s["by_category"].items(), key=lambda kv: (kv[1]["passed"] / kv[1]["cases"], kv[1]["cases"]))
names = [k.capitalize() for k, _ in cats]
passed = [v["passed"] for _, v in cats]
failed = [v["cases"] - v["passed"] for _, v in cats]
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
fig, ax = plt.subplots(figsize=(8.5, 4))
ax.barh(names, passed, color="#0E7490", label="Passed")
ax.barh(names, failed, left=passed, color="#FDBA74", label="Failed")
for i, (p, f) in enumerate(zip(passed, failed)):
    ax.text(p + f + 0.2, i, f"{p} of {p + f}", va="center", fontsize=10)
ax.set(title=f"{s['passed']} of {s['cases']} test tickets passed, {s['wrong_action_rate']:.0%} wrong actions", xlabel="Tickets", xlim=(0, 17.5))
ax.legend(frameon=False, loc="lower right")
fig.tight_layout()
(HERE.parent / "docs").mkdir(exist_ok=True)
fig.savefig(HERE.parent / "docs" / "eval_by_category.png")
