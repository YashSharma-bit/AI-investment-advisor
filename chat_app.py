import os
from datetime import datetime



import streamlit as st
import pandas as pd
import yfinance as yf
from openai import OpenAI  # for LLM follow-ups
from dotenv import load_dotenv
load_dotenv()

from agents import risk_agent, strategy_agent, explanation_agent
from services import get_trend_for_symbol
from products import get_products_for_profile

LOG_FILE = "advisor_log.csv"


# ---------------- Logging ----------------
def log_session(profile, risk_level, allocation, trends):
    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "age": profile["age"],
        "income": profile["income"],
        "savings": profile["savings"],
        "horizon_years": profile["horizon_years"],
        "reaction": profile["reaction"],
        "risk_level": risk_level,
        "equity_pct": allocation["equity"],
        "index_funds_pct": allocation["index_funds"],
        "bonds_pct": allocation["bonds"],
        "trends": str(trends),
    }

    file_exists = os.path.isfile(LOG_FILE)
    df = pd.DataFrame([row])

    if file_exists:
        df.to_csv(LOG_FILE, mode="a", header=False, index=False)
    else:
        df.to_csv(LOG_FILE, mode="w", header=True, index=False)


# --------------- Profile Q&A --------------
PROFILE_QUESTIONS = [
    {"key": "age", "text": "What is your **age**?", "type": "int"},
    {
        "key": "income",
        "text": "Approx **monthly income** (in INR)?",
        "type": "int",
    },
    {
        "key": "savings",
        "text": "Approx **total savings/investments** you already have (in INR)?",
        "type": "int",
    },
    {
        "key": "horizon_years",
        "text": "For how many **years** do you plan to stay invested?",
        "type": "int",
    },
    {
        "key": "reaction",
        "text": (
            "If your investments fell **20% in a year**, how would you react?\n\n"
            "Type:\n"
            "- `a` → I would panic and sell everything\n"
            "- `b` → I would be uncomfortable but hold\n"
            "- `c` → I would invest more (buy the dip)"
        ),
        "type": "choice",
        "choices": ["a", "b", "c"],
    },
]


# -------------- SIP simulation ------------
def run_sip_simulation(monthly_investment: float, years: int, annual_return_pct: float) -> pd.DataFrame:
    if monthly_investment <= 0 or years <= 0 or annual_return_pct <= 0:
        return pd.DataFrame()

    r = (annual_return_pct / 100.0) / 12.0
    n_months = years * 12

    values = []
    balance = 0.0
    for month in range(1, n_months + 1):
        balance = balance * (1.0 + r) + monthly_investment
        if month % 12 == 0:
            year = month // 12
            values.append({"year": year, "portfolio_value": round(balance, 2)})

    return pd.DataFrame(values)


# -------- Price history for charts --------
def get_price_history(symbol: str, period: str = "6mo") -> pd.DataFrame:
    """
    Download price history and return a simple DataFrame with columns:
    - Close
    - MA20
    - MA50

    It also handles MultiIndex columns that appear for some symbols like ^NSEI.
    """
    try:
        data = yf.download(symbol, period=period, interval="1d", progress=False)
    except Exception:
        return pd.DataFrame()

    if data.empty:
        return pd.DataFrame()

    # Handle MultiIndex columns (e.g. ('Close', '^NSEI'))
    if isinstance(data.columns, pd.MultiIndex):
        # If there is a 'Close' level, use that
        if "Close" in data.columns.get_level_values(0):
            closes = data["Close"]
            # If multiple symbols, pick the first column
            if isinstance(closes, pd.DataFrame):
                closes = closes.iloc[:, 0]
        else:
            # Fallback: just take the first column of the whole DataFrame
            closes = data.iloc[:, 0]
        df = closes.to_frame(name="Close")
    else:
        # Simple case: single-level columns
        if "Close" not in data.columns:
            return pd.DataFrame()
        df = data[["Close"]].copy()

    # Add moving averages
    df["MA20"] = df["Close"].rolling(window=20).mean()
    df["MA50"] = df["Close"].rolling(window=50).mean()

    return df



# ---------- Session state helpers ---------
def init_state():
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "profile_answers" not in st.session_state:
        st.session_state.profile_answers = {}
    if "current_q_index" not in st.session_state:
        st.session_state.current_q_index = 0
    if "conversation_stage" not in st.session_state:
        st.session_state.conversation_stage = "intro"  # intro -> asking -> done
    if "last_result" not in st.session_state:
        st.session_state.last_result = None  # (profile, risk, allocation, trends)
    if "last_products" not in st.session_state:
        st.session_state.last_products = []


def add_assistant_message(text: str):
    st.session_state.chat_history.append({"role": "assistant", "content": text})


def add_user_message(text: str):
    st.session_state.chat_history.append({"role": "user", "content": text})


# ------------- LLM follow-up --------------
def answer_followup(user_question: str,
                    profile: dict,
                    risk_level: str,
                    allocation: dict,
                    trends: list,
                    products: list) -> str:
    """
    Uses OpenAI to answer follow-up questions in a human, conversational way,
    using the context from the advisor (profile, allocation, trends, products).
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return (
            "I can only give basic rule-based answers right now because no OpenAI API key is set.\n\n"
            "Set the environment variable OPENAI_API_KEY and restart the app to enable smart Q&A."
        )

    client = OpenAI(api_key=api_key)

    # Build a compact context string for the model
    trend_summaries = []
    for t in trends or []:
        symbol = t.get("symbol", "N/A")
        signal = t.get("signal") or t.get("trend") or "unknown"
        comment = t.get("comment", "")
        trend_summaries.append(f"{symbol}: {signal} ({comment})")
    trend_text = "\n".join(trend_summaries) or "No trend data."

    product_summaries = []
    for p in products or []:
        product_summaries.append(
            f"{p['name']} [{p['type']}, risk={p['risk']}, strategies={', '.join(p['strategy'])}] - {p['notes']}"
        )
    product_text = "\n".join(product_summaries) or "No specific products suggested."

    context = f"""
User profile:
- Age: {profile['age']}
- Monthly income (INR): {profile['income']}
- Total savings (INR): {profile['savings']}
- Investment horizon (years): {profile['horizon_years']}
- Risk reaction code (a/b/c): {profile['reaction']}
- Risk level (derived): {risk_level.upper()}

Suggested allocation (%):
- Equity: {allocation['equity']}%
- Index funds: {allocation['index_funds']}%
- Bonds: {allocation['bonds']}%

Market trends (high level):
{trend_text}

Example products the rule-based engine likes for this user:
{product_text}
""".strip()

    system_prompt = (
        "You are an educational personal investment assistant for an Indian retail investor.\n"
        "You MUST NOT give direct trading or stock-picking orders or guaranteed returns.\n"
        "You can explain risk, diversification, asset allocation, SIPs, market trends, and product types.\n"
        "Always remind that this is not real financial advice, only for learning.\n"
        "Keep answers short, clear, and friendly. Use simple language.\n"
    )

    try:
        completion = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nUser question:\n{user_question}",
                },
            ],
            temperature=0.5,
        )
        answer = completion.choices[0].message.content.strip()
        return answer + "\n\n⚠ Reminder: This is for learning only, not real financial advice."
    except Exception as e:
        return f"LLM error: {e}\n\nI'll fall back to simple rule-based advice for now."


# ------------- Chat flow logic ------------
def process_user_reply(user_text: str):
    stage = st.session_state.conversation_stage

    if stage == "intro":
        st.session_state.conversation_stage = "asking"
        st.session_state.current_q_index = 0
        ask_next_question()
        return

    if stage == "asking":
        handle_profile_answer(user_text)
        return

    if stage == "done":
        handle_followup_question(user_text)
        return


def ask_next_question():
    idx = st.session_state.current_q_index
    if idx < len(PROFILE_QUESTIONS):
        q = PROFILE_QUESTIONS[idx]
        add_assistant_message(q["text"])
    else:
        run_advisor_pipeline()


def handle_profile_answer(user_text: str):
    idx = st.session_state.current_q_index
    if idx >= len(PROFILE_QUESTIONS):
        run_advisor_pipeline()
        return

    q = PROFILE_QUESTIONS[idx]
    key = q["key"]
    q_type = q["type"]

    if q_type == "int":
        try:
            value = int(user_text)
        except ValueError:
            add_assistant_message("Please enter a **number** (e.g., 25).")
            return
    elif q_type == "choice":
        value = user_text.strip().lower()
        if value not in q["choices"]:
            add_assistant_message("Please reply with one of: `a`, `b`, or `c`.")
            return
    else:
        value = user_text

    st.session_state.profile_answers[key] = value
    st.session_state.current_q_index += 1

    if st.session_state.current_q_index < len(PROFILE_QUESTIONS):
        ask_next_question()
    else:
        run_advisor_pipeline()


def run_advisor_pipeline():
    st.session_state.conversation_stage = "done"

    profile = {
        "age": st.session_state.profile_answers["age"],
        "income": st.session_state.profile_answers["income"],
        "savings": st.session_state.profile_answers["savings"],
        "horizon_years": st.session_state.profile_answers["horizon_years"],
        "reaction": st.session_state.profile_answers["reaction"],
    }

    risk_level = risk_agent(profile)
    allocation = strategy_agent(risk_level, profile["horizon_years"])

    example_symbols = ["^NSEI", "^BSESN"]
    trends = []

    add_assistant_message("Got it, let me analyze your profile and current market trends...")

    for sym in example_symbols:
        try:
            t = get_trend_for_symbol(sym)
            trends.append(t)
        except Exception as e:
            trends.append({
                "symbol": sym,
                "trend": "unknown",
                "comment": f"Error: {e}",
            })

    explanation = explanation_agent(profile, risk_level, allocation, trends)

    st.session_state.last_result = (profile, risk_level, allocation, trends)

    try:
        log_session(profile, risk_level, allocation, trends)
    except Exception as e:
        add_assistant_message(f"(Note: logging failed: {e})")

    add_assistant_message(explanation)


def handle_followup_question(user_text: str):
    if not st.session_state.last_result:
        add_assistant_message("I need to analyze your profile first. Say 'hi' to begin.")
        st.session_state.conversation_stage = "intro"
        return

    profile, risk_level, allocation, trends = st.session_state.last_result
    products = st.session_state.get("last_products", [])

    reply = answer_followup(
        user_question=user_text,
        profile=profile,
        risk_level=risk_level,
        allocation=allocation,
        trends=trends,
        products=products,
    )

    add_assistant_message(reply)


# ----------------- Main UI ----------------
def main():
    st.set_page_config(page_title="Personal Investment Advisor (Demo)", page_icon="💹")
    init_state()

    st.title("💹 Personal Investment Advisor (Educational Demo)")
    st.markdown(
        "I'm an **educational** investment assistant. "
        "I’ll ask you a few questions, estimate your risk level, "
        "suggest a simple allocation, run a basic SIP simulation, "
        "and show simple market trend analysis.\n\n"
        "⚠ This is **not** real financial advice."
    )

    # ---------- SIDEBAR ----------
    with st.sidebar:
        st.header("Session Summary")

        if st.session_state.last_result:
            profile, risk_level, allocation, trends = st.session_state.last_result
            st.markdown(f"**Risk level:** `{risk_level.upper()}`")
            st.markdown(f"**Age:** `{profile['age']}`")
            st.markdown(f"**Horizon:** `{profile['horizon_years']}` years")

            # Allocation
            alloc_df = pd.DataFrame(
                {"category": list(allocation.keys()), "percent": list(allocation.values())}
            )
            st.subheader("Allocation")
            st.table(alloc_df)
            st.bar_chart(alloc_df.set_index("category"))

            # Products
            st.subheader("Example Products")
            preferred_strategy = "growth" if risk_level == "high" else "balanced"
            product_list = get_products_for_profile(risk_level, preferred_strategy=preferred_strategy)
            st.session_state.last_products = product_list

            if product_list:
                for p in product_list:
                    st.markdown(f"- **{p['name']}** ({p['type']}) – {p['notes']}")
            else:
                st.write("No suggestions available for this profile.")

            # Trends
            st.subheader("Market Trends")
            try:
                trends_df = pd.DataFrame(trends)
                if not trends_df.empty:
                    st.table(trends_df[["symbol", "trend", "comment"]])
                else:
                    st.write("No trend data.")
            except Exception:
                st.write("Trend data not available.")

            # SIP
            st.subheader("SIP Simulation")
            default_years = profile["horizon_years"] if profile["horizon_years"] > 0 else 10
            monthly = st.number_input("Monthly SIP amount (INR)", min_value=0, value=10000, step=1000)
            sip_years = st.number_input("SIP duration (years)", min_value=1, value=default_years, step=1)
            exp_return = st.number_input("Expected annual return (%)", min_value=1.0, value=12.0, step=0.5)

            if monthly > 0:
                sip_df = run_sip_simulation(monthly, int(sip_years), float(exp_return))
                if not sip_df.empty:
                    st.caption("Estimated portfolio value over time (simple compounding model).")
                    st.line_chart(sip_df.set_index("year")["portfolio_value"])
                    st.table(sip_df)

        else:
            st.write("No analysis done yet.")

        # Price chart
        st.subheader("Price Chart")
        symbol_for_chart = st.text_input("Symbol for chart", value="^NSEI")
        if symbol_for_chart:
            hist_df = get_price_history(symbol_for_chart)
            if not hist_df.empty:
                st.caption("Close price with 20-day & 50-day moving averages.")
                st.line_chart(hist_df)
            else:
                st.write("Could not load price data for this symbol.")

        # History
        st.subheader("Past Sessions (last 5)")
        if os.path.isfile(LOG_FILE):
            try:
                log_df = pd.read_csv(LOG_FILE)
                if not log_df.empty:
                    st.table(
                        log_df[["timestamp", "age", "risk_level", "equity_pct", "bonds_pct"]]
                        .tail(5)
                        .reset_index(drop=True)
                    )
            except Exception:
                st.write("Could not read history log.")
        else:
            st.write("No history yet.")

        if st.button("🔁 Start over"):
            for key in [
                "chat_history",
                "profile_answers",
                "current_q_index",
                "conversation_stage",
                "last_result",
                "last_products",
            ]:
                if key in st.session_state:
                    del st.session_state[key]
            init_state()
            add_assistant_message("Let's start over. Say anything to begin 🙂")

    # ---------- MAIN CHAT ----------
    st.divider()
    st.subheader("Chat with your advisor")

    if not st.session_state.chat_history:
        add_assistant_message(
            "Hi, I'm your personal investment assistant 🤖.\n\n"
            "Say **hi** or anything to begin, and I'll ask you a few questions!"
        )

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Type your message here...")

    if user_input:
        add_user_message(user_input)
        process_user_reply(user_input)
        st.rerun()


if __name__ == "__main__":
    main()
