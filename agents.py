# agents.py

def user_profile_agent():
    """
    Console version (not used in Streamlit now, but kept for reuse).
    """
    print("Welcome to your Personal Investment Advisor (Educational Only)!")
    print("I'll ask a few questions to understand your risk profile.\n")

    age = int(input("1) What is your age? "))
    income = int(input("2) Approx monthly income (in INR)? "))
    savings = int(input("3) Approx total savings/investments you already have (in INR)? "))
    horizon = int(input("4) How many years do you plan to stay invested? "))

    print("\n5) How would you react if your investments fell 20% in a year?")
    print("   a) I would panic and sell everything")
    print("   b) I would be uncomfortable but hold")
    print("   c) I would invest more (buy the dip)")
    reaction = input("   Your choice (a/b/c): ").strip().lower()

    return {
        "age": age,
        "income": income,
        "savings": savings,
        "horizon_years": horizon,
        "reaction": reaction
    }


def risk_agent(profile: dict) -> str:
    """
    Turns the raw profile into a risk level: low / medium / high.
    """
    score = 0

    # Age: younger → can usually take more risk
    if profile["age"] < 30:
        score += 2
    elif profile["age"] <= 45:
        score += 1

    # Horizon: longer → more risk capacity
    if profile["horizon_years"] >= 10:
        score += 2
    elif profile["horizon_years"] >= 5:
        score += 1

    # Emotional reaction to a loss
    r = profile["reaction"]
    if r == "b":
        score += 1
    elif r == "c":
        score += 2

    # Map score to category
    if score <= 2:
        return "low"
    elif score <= 4:
        return "medium"
    else:
        return "high"


def strategy_agent(risk_level: str, horizon_years: int) -> dict:
    """
    Simple rule-based allocation based on risk level.
    Returns percentages that sum to ~100.
    """
    if risk_level == "low":
        allocation = {"equity": 30, "index_funds": 30, "bonds": 40}
    elif risk_level == "medium":
        allocation = {"equity": 50, "index_funds": 30, "bonds": 20}
    else:  # high
        allocation = {"equity": 70, "index_funds": 20, "bonds": 10}

    # If horizon is very short, be more conservative
    if horizon_years < 3 and allocation["equity"] >= 10:
        allocation["equity"] -= 10
        allocation["bonds"] += 10

    return allocation


def explanation_agent(profile: dict,
                      risk_level: str,
                      allocation: dict,
                      trends: list | None = None) -> str:
    """
    Builds a human-readable explanation string from:
    - profile
    - risk level
    - allocation
    - optional market trends info
    """
    lines = []
    lines.append("Here is your educational investment summary:\n")
    lines.append(f"- Age: {profile['age']}")
    lines.append(f"- Investment horizon: {profile['horizon_years']} years")
    lines.append(f"- Estimated risk level: {risk_level.upper()}\n")

    lines.append("Suggested allocation:")
    for k, v in allocation.items():
        lines.append(f"  - {k}: {v}%")

    # Add trend-based commentary if available
    if trends:
        lines.append("\n\nMarket trend overview (for the symbols I checked):")
        for t in trends:
            symbol = t.get("symbol", "N/A")
            # support both 'signal' and 'trend' keys
            overall = (t.get("signal") or t.get("trend") or "unknown").lower()
            comment = t.get("comment", "")

            # simple emojis based on trend
            if "strong up" in overall:
                emoji = "🟢"
            elif "mild up" in overall or ("uptrend" in overall and "strong" not in overall):
                emoji = "🟢"
            elif "down" in overall:
                emoji = "🔴"
            elif "sideways" in overall or "mixed" in overall:
                emoji = "🟡"
            else:
                emoji = "⚪"

            pretty_overall = overall.capitalize() if overall != "unknown" else "Unknown trend"
            if comment:
                lines.append(f"  - {symbol}: {emoji} {pretty_overall} — {comment}")
            else:
                lines.append(f"  - {symbol}: {emoji} {pretty_overall}")

        lines.append(
            "\nI use price vs moving averages (short / mid / long term) to judge whether markets "
            "look more bullish, bearish, or sideways."
        )

    lines.append("\n\n⚠ Note: This is NOT real financial advice, only a learning demo.")
    return "\n".join(lines)
