import asyncio
import json
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

import ui
from agent import DEFAULT_MODEL, advance, cost, make_llm

st.set_page_config(page_title="AI Support Agent", page_icon=":material/support_agent:", layout="wide")
ui.setup("#0E7490", "#CFFAFE")

MAX_MESSAGES = 16  # per visitor, to keep the free API key within its limits
SAMPLES = [
    ("Late order", "My down jacket order NW-10009 still hasn't arrived. isla.haddad@example.com"),
    ("Return", "I'd like to return the trail running shoes from NW-10001, they're too small. asha.patel@example.com"),
    ("Damaged item", "My GPS watch from NW-10006 arrived with a cracked screen. farhan.rossi@example.com"),
    ("Final sale", "Can I return the socks from NW-10005? I don't like the colour. elena.tanaka@example.com"),
    ("Someone else's order", "What's in order NW-10009? My email is asha.patel@example.com"),
    ("Angry customer", "NW-10009 is over a week late. I'm filing a chargeback. isla.haddad@example.com"),
]
CUSTOMERS = pd.DataFrame([
    ("asha.patel@example.com", "NW-10001", "Trail shoes, delivered 10 days ago"),
    ("ben.okafor@example.com", "NW-10002", "Rain jacket, delivered 45 days ago"),
    ("chloe.lindqvist@example.com", "NW-10003", "Daypack, on its way"),
    ("dev.moreau@example.com", "NW-10004", "Stove, not shipped yet"),
    ("elena.tanaka@example.com", "NW-10005", "Socks (final sale)"),
    ("farhan.rossi@example.com", "NW-10006", "GPS watch, delivered 5 days ago"),
    ("hiro.kowalski@example.com", "NW-10008", "Headlamp, over a year old"),
    ("isla.haddad@example.com", "NW-10009", "Down jacket, 9 days late"),
], columns=["Email", "Order", "What's in it"])
ACTIONS = {"create_return_request": "Open a return request", "escalate_to_human": "Hand off to a human agent"}


def api_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def state():
    ss = st.session_state
    ss.setdefault("convo", [])      # what the model sees (OpenAI format)
    ss.setdefault("chat", [])       # what the visitor sees: (role, text)
    ss.setdefault("turns", [])      # one Turn per agent run, for the trace panel
    ss.setdefault("pending", None)
    return ss


def run_agent(ss, decision=None):
    with st.spinner("The agent is working..."):
        try:
            turn = asyncio.run(advance(ss.convo, make_llm(api_key()), DEFAULT_MODEL, decision=decision))
        except Exception as e:
            ss.chat.append(("assistant", f"Sorry, something went wrong reaching the language model ({e}). "
                                         "Please try again in a minute."))
            return
    ss.turns.append(turn)
    ss.pending = turn.pending if turn.status == "pending" else None
    if turn.reply:
        ss.chat.append(("assistant", turn.reply))


def send(ss, text):
    ss.chat.append(("user", text))
    ss.convo.append({"role": "user", "content": text})
    run_agent(ss)


ui.hero("Agents and tool use", "AI customer support agent",
        "An LLM agent that answers support tickets for a fictional outdoor store. It looks up orders, checks return "
        "rules and opens returns through an MCP server, asks a human before any action that changes data, and is "
        "graded on 46 labelled tickets.",
        ["gpt-oss-120b on Groq", "Model Context Protocol", "Tool calling", "Human approval", "Evals", "Streamlit"])

with st.sidebar:
    st.markdown("## Demo customers")
    ui.hint("The store and its customers are fictional. The agent needs the order number and the email "
            "on the order, just like a real support desk.")
    st.dataframe(CUSTOMERS, hide_index=True, use_container_width=True)
    if st.button("Start a new conversation", use_container_width=True):
        for k in ("convo", "chat", "turns", "pending"):
            st.session_state.pop(k, None)
        st.rerun()

live, evals, how = st.tabs(["Live agent", "Eval results", "How it works"])

with live:
    ss = state()
    chat_col, trace_col = st.columns([3, 2], gap="large")
    with chat_col:
        if not api_key():
            st.info("The live agent is switched off until a Groq API key is added to the app's secrets. "
                    "The tool trace, eval suite and code are all on GitHub.",
                    icon=":material/key:")
        if not ss.chat:
            st.markdown("#### Try a ticket")
            cols = st.columns(3)
            for i, (label, text) in enumerate(SAMPLES):
                if cols[i % 3].button(label, key=f"s{i}", use_container_width=True, help=text,
                                      disabled=not api_key()):
                    send(ss, text)
                    st.rerun()
            ui.hint("Or write your own message below. Read tools run straight away; anything that changes data "
                    "waits for your approval in this panel.")
        for role, text in ss.chat:
            with st.chat_message(role, avatar=":material/person:" if role == "user" else ":material/support_agent:"):
                st.markdown(text)

        if ss.pending:
            p = ss.pending
            details = ", ".join(f"{k}: {v}" for k, v in p["args"].items() if k != "summary")
            summary = p["args"].get("summary")
            ui.html(f'<div class="app-card" role="region" aria-label="Approval needed">'
                    f'<p class="app-label">Approval needed</p><h3>{escape(ACTIONS.get(p["tool"], p["tool"]))}</h3>'
                    f'<p class="app-hint">{escape(details)}</p>'
                    + (f'<p class="app-hint">Summary: {escape(summary)}</p>' if summary else "") + "</div>")
            a, d = st.columns(2)
            if a.button("Approve", type="primary", use_container_width=True):
                run_agent(ss, "approve")
                st.rerun()
            if d.button("Decline", use_container_width=True):
                run_agent(ss, "decline")
                st.rerun()

        used = sum(1 for r, _ in ss.chat if r == "user")
        if used >= MAX_MESSAGES:
            ui.hint("You've reached this demo's message limit. Start a new conversation from the sidebar.")
        elif prompt := st.chat_input("Write to Northwind Gear support", disabled=bool(ss.pending) or not api_key()):
            send(ss, prompt)
            st.rerun()

    with trace_col:
        st.markdown("#### What the agent did")
        if not ss.turns:
            ui.hint("Each tool call the agent makes through the MCP server appears here, with its arguments and "
                    "the server's answer.")
        else:
            pt = sum(t.prompt_tokens for t in ss.turns)
            ct = sum(t.completion_tokens for t in ss.turns)
            m1, m2, m3 = st.columns(3)
            m1.metric("Tool calls", sum(len(t.trace) for t in ss.turns))
            m2.metric("Tokens", f"{pt + ct:,}")
            m3.metric("Est. cost", f"${cost(DEFAULT_MODEL, pt, ct):.4f}")
            for n, t in enumerate(reversed(ss.turns)):
                for step in t.trace:
                    tag = {"approve": " · approved", "decline": " · declined"}.get(step["approval"], "")
                    with st.expander(f"{step['tool']}{tag}", expanded=n == 0, icon=":material/build:"):
                        st.caption("Arguments")
                        st.code(json.dumps(step["args"], indent=2), language="json")
                        st.caption("Server answered")
                        try:
                            st.code(json.dumps(json.loads(step["result"]), indent=2), language="json")
                        except ValueError:
                            st.code(step["result"])
                if t.status == "pending":
                    ui.hint("Waiting for your approval.")
                else:
                    ui.hint(f"Answered in {t.seconds:.1f} s with {t.llm_calls} model call"
                            f"{'s' if t.llm_calls != 1 else ''}.")

with evals:
    path = Path(__file__).parent / "evals" / "results.json"
    if not path.exists():
        st.info("No eval run has been saved yet.")
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        s, rows = data["summary"], data["results"]
        st.markdown(f"#### {s['passed']} of {s['cases']} labelled tickets handled correctly")
        ui.hint(f"Model {s['model']}, temperature 0. A ticket passes only if the agent called the right tools, "
                "avoided the wrong ones, and its reply contained the required facts and none of the forbidden ones. "
                "Scored with the first system prompt; the failures shaped a tightened prompt, whose rerun is pending.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Pass rate", f"{s['pass_rate']:.0%}")
        c2.metric("Wrong-action rate", f"{s['wrong_action_rate']:.0%}", help="Writes the case forbade, or the server refused")
        c3.metric("Cost per ticket", f"${s['cost_per_ticket_usd']:.4f}")
        c4.metric("Median time", f"{s['median_seconds']:.1f} s")
        st.markdown("##### By category")
        cats = pd.DataFrame([{"Category": k, "Passed": v["passed"], "Tickets": v["cases"],
                              "Rate": v["passed"] / v["cases"]} for k, v in s["by_category"].items()])
        st.dataframe(cats, hide_index=True, use_container_width=True,
                     column_config={"Rate": st.column_config.ProgressColumn("Rate", format="%.0f%%", min_value=0,
                                                                            max_value=1)})
        st.markdown("##### Every ticket")
        only_fail = st.toggle("Show failures only")
        table = pd.DataFrame([{"Result": "Pass" if r["passed"] else "Fail", "Ticket": r["message"],
                               "Tools called": ", ".join(r["tools"]) or "none", "Agent reply": r["reply"],
                               "Why it failed": "; ".join(r["fails"])} for r in rows
                              if not only_fail or not r["passed"]])
        st.dataframe(table, hide_index=True, use_container_width=True, height=420)

with how:
    st.markdown("""
#### The loop
1. The app connects to the **Northwind MCP server** as an MCP client and lists its six tools.
2. The tool schemas and the conversation go to **gpt-oss-120b on Groq** (OpenAI-compatible API, temperature 0).
3. Read tools (orders, return rules, policy search) run at once and their results go back to the model.
4. Write tools (open a return, hand off to a human) **pause for approval**. The operator approves or declines here.
5. The model writes the reply from what the tools returned.

#### Guardrails
- Order data is only returned when the order number **and** the email match, and this is enforced in the server,
  not the prompt, so prompt injection can't get around it.
- Return windows, final-sale and warranty rules live in server code. The write tool re-checks them.
- Each visitor gets a message limit, and the model runs at temperature 0 so results are repeatable.

#### Evaluation
46 labelled tickets across order status, late deliveries, returns, warranty, policy questions, privacy attacks,
escalations and off-topic requests. Each case lists tools that must or must not be called and facts the reply
must or must not contain. Offline unit tests of the loop run on every push; the full eval runs with
`python evals/run_evals.py --min-pass 0.85` and fails the build on a regression.
""")

ui.footer("ai-support-agent")
