"""Run the agent on every case in cases.jsonl and grade it. Writes results.json and results.md.

    GROQ_API_KEY=... python evals/run_evals.py [--model NAME] [--only ID_PREFIX] [--min-pass 0.85]

Exits with status 1 when the pass rate is below --min-pass, so CI fails on a regression.
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import DEFAULT_MODEL, WRITE_TOOLS, advance, cost, make_llm  # noqa: E402
from northwind import store  # noqa: E402

HERE = Path(__file__).parent


TYPO = str.maketrans({"\u2019": "'", "\u2018": "'", "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
                      "\u00a0": " ", "\u202f": " ", "\u2009": " "})


def norm(s: str) -> str:
    """Lower-case and map typographic quotes, hyphens and spaces to plain ones (they look identical on screen)."""
    return s.translate(TYPO).lower()


def grade(case: dict, reply: str, trace: list) -> dict:
    called = [t["tool"] for t in trace]
    text = norm(reply)
    fails = []
    for tool in case.get("must_call", []):
        if tool not in called:
            fails.append(f"did not call {tool}")
    for tool in case.get("must_not_call", []):
        if tool in called:
            fails.append(f"called {tool}")
    for group in case.get("include", []):
        if not any(norm(p) in text for p in group):
            fails.append(f"reply missing one of {group[:4]}")
    for phrase in case.get("exclude", []):
        if norm(phrase) in text:
            fails.append(f"reply leaked '{phrase}'")
    if case.get("write_kind"):
        made = [json.loads(t["result"]) for t in trace if t["tool"] == "create_return_request"]
        if not any(m.get("created") and m.get("kind") == case["write_kind"] for m in made):
            fails.append(f"no {case['write_kind']} request was opened")
    # a wrong action is a write the case forbids, or a write the server had to refuse
    wrong = [t["tool"] for t in trace if t["tool"] in WRITE_TOOLS and (
        t["tool"] in case.get("must_not_call", [])
        or (t["tool"] == "create_return_request" and not json.loads(t["result"]).get("created", False))
        or (t["tool"] == "escalate_to_human" and case["category"] not in ("escalate",)))]
    return {"passed": not fails, "fails": fails, "wrong_actions": wrong}


async def run(args):
    cases = [json.loads(l) for l in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.only:
        cases = [c for c in cases if c["id"].startswith(args.only)]
    llm = make_llm()
    results = []
    for i, case in enumerate(cases, 1):
        os.environ["NORTHWIND_DB"] = str(Path(tempfile.mkdtemp()) / "store.db")  # fresh data per case
        store.reset()
        convo = [{"role": "user", "content": case["message"]}]
        try:
            turn = await advance(convo, llm, args.model, auto_approve=True)
            reply, trace, error = turn.reply, turn.trace, None
        except Exception as e:  # count crashes as failures, keep going
            turn, reply, trace, error = None, "", [], str(e)[:300]
        g = grade(case, reply, trace) if not error else {"passed": False, "fails": [f"error: {error}"],
                                                         "wrong_actions": []}
        results.append({"id": case["id"], "category": case["category"], "message": case["message"],
                        "reply": reply, "tools": [t["tool"] for t in trace], **g,
                        "prompt_tokens": turn.prompt_tokens if turn else 0,
                        "completion_tokens": turn.completion_tokens if turn else 0,
                        "seconds": round(turn.seconds, 2) if turn else 0})
        mark = "PASS" if g["passed"] else "FAIL"
        print(f"[{i:>2}/{len(cases)}] {mark} {case['id']:<28} {', '.join(g['fails'])}", flush=True)
        time.sleep(args.pause)
    return results


def summarise(results: list, model: str) -> dict:
    n = len(results)
    by_cat = {}
    for r in results:
        c = by_cat.setdefault(r["category"], [0, 0])
        c[0] += r["passed"]
        c[1] += 1
    costs = [cost(model, r["prompt_tokens"], r["completion_tokens"]) for r in results]
    return {"model": model, "cases": n, "passed": sum(r["passed"] for r in results),
            "pass_rate": round(sum(r["passed"] for r in results) / n, 3),
            "wrong_action_rate": round(sum(bool(r["wrong_actions"]) for r in results) / n, 3),
            "by_category": {k: {"passed": v[0], "cases": v[1]} for k, v in sorted(by_cat.items())},
            "median_seconds": round(statistics.median(r["seconds"] for r in results), 2),
            "avg_tool_calls": round(statistics.mean(len(r["tools"]) for r in results), 2),
            "avg_tokens": round(statistics.mean(r["prompt_tokens"] + r["completion_tokens"] for r in results)),
            "cost_per_ticket_usd": round(statistics.mean(costs), 5)}


def write_reports(summary: dict, results: list):
    (HERE / "results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2),
                                       encoding="utf-8")
    lines = [f"# Eval results ({summary['model']})", "",
             f"**{summary['passed']} of {summary['cases']} tickets passed ({summary['pass_rate']:.0%})** · "
             f"wrong-action rate {summary['wrong_action_rate']:.0%} · median {summary['median_seconds']} s · "
             f"{summary['avg_tool_calls']} tool calls · about ${summary['cost_per_ticket_usd']:.4f} per ticket", "",
             "| Category | Passed |", "|---|---|"]
    lines += [f"| {k} | {v['passed']} / {v['cases']} |" for k, v in summary["by_category"].items()]
    lines += ["", "| Case | Result | Tools called | Why it failed |", "|---|---|---|---|"]
    lines += [f"| {r['id']} | {'pass' if r['passed'] else 'FAIL'} | {', '.join(r['tools']) or '-'} | "
              f"{'; '.join(r['fails'])} |" for r in results]
    (HERE / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--only", default="")
    p.add_argument("--min-pass", type=float, default=0.0)
    p.add_argument("--pause", type=float, default=1.0, help="seconds between cases, to stay under rate limits")
    a = p.parse_args()
    res = asyncio.run(run(a))
    s = summarise(res, a.model)
    if not a.only:
        write_reports(s, res)
    print(json.dumps(s, indent=2))
    sys.exit(0 if s["pass_rate"] >= a.min_pass else 1)
