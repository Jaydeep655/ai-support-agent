# AI customer support agent (MCP + tool calling + evals)

[![tests](https://github.com/Jaydeep655/ai-support-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Jaydeep655/ai-support-agent/actions/workflows/ci.yml)

**Live demo:** https://jaydeep-support-agent.streamlit.app

An LLM agent that answers support tickets for **Northwind Gear**, a fictional outdoor store. It works through
the [Northwind MCP server](https://github.com/Jaydeep655/support-mcp-server): it looks up orders, checks return
rules, opens returns and hands off to a human. Anything that changes data waits for an operator's approval.

![The agent answering a late-order ticket, with its tool calls on the right](docs/demo.png)

## How it works

```mermaid
flowchart LR
    C[Customer] --> S[Streamlit app] --> A[Agent loop]
    A <-->|messages and tool schemas| M[gpt-oss-120b on Groq]
    A -->|read tools| N[Northwind MCP server<br/>6 tools, SQLite]
    A -->|write tools| H{Operator approves?}
    H -->|yes| N
    H -->|no: told to the model| A
```

- **Agent loop** (`agent.py`): lists the MCP server's tools, gives their JSON schemas to the model, runs the
  calls it asks for, and loops until it writes a reply (max 8 steps, temperature 0, retries on rate limits).
- **Human in the loop:** `create_return_request` and `escalate_to_human` pause the loop. The app shows the
  exact action and arguments; a declined action is reported back to the model so it can tell the customer.
- **Guardrails in the server, not the prompt:** order data needs a matching order number and email, and the
  return rules are re-checked by the write tool, so a prompt injection cannot get around them.
- **Cost and trace:** every turn shows its tool calls, tokens, time and estimated cost.

## Evaluation

`evals/cases.jsonl` holds 46 labelled tickets: order status, late deliveries, returns, damage and warranty
claims, policy questions, privacy attacks (wrong email, prompt injection), escalations, missing details and
off-topic requests. Each case lists tools that **must** and **must not** be called, facts the reply must
contain, and facts it must never contain. Grading is deterministic, so it can gate CI.

```bash
python evals/run_evals.py --min-pass 0.85   # writes evals/results.json and results.md
```

> **First scored run (gpt-oss-120b on Groq, 46 tickets):** 34 passed (74%), **0% wrong actions** (no forbidden
> or refused write), about $0.0004 per ticket. All 15 status, 4 privacy-attack and 2 out-of-scope tickets passed.
> The failures (mostly asking for details the customer had already given, and not escalating) led to a
> tightened system prompt; its rerun is pending (free-tier daily token limit). Full results: `evals/results.md`.

![Pass rate by ticket category](docs/eval_by_category.png)

Reported metrics: pass rate (overall and by category), wrong-action rate (writes the case forbade, or the
server refused), median latency, tool calls, tokens and cost per ticket.

## Tests and CI

`tests/test_agent_loop.py` checks the loop offline with a scripted fake LLM against the real MCP server:
read tools run, write tools pause for approval, declines reach the model, and bad tool arguments come back
as errors instead of crashing. GitHub Actions runs these on every push, and runs the full eval suite too
when a `GROQ_API_KEY` repository secret is set.

## Run it

```bash
pip install -r requirements.txt
echo 'GROQ_API_KEY = "..."' > .streamlit/secrets.toml   # free key from console.groq.com
streamlit run app.py
```

Built by [Jaydeep Dandiwala](https://github.com/Jaydeep655). All customers and orders are fictional.
