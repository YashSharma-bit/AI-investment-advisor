from agents import user_profile_agent, risk_agent, strategy_agent, explanation_agent
from services import get_trend_for_symbol


def main():
    profile = user_profile_agent()
    risk_level = risk_agent(profile)
    allocation = strategy_agent(risk_level, profile["horizon_years"])

    # Example: check trend for some broad market indexes (replace with what you like)
    example_symbols = ["^NSEI", "^BSESN"]  # NIFTY 50, SENSEX (these are just examples)
    trends = [get_trend_for_symbol(sym) for sym in example_symbols]

    explanation = explanation_agent(profile, risk_level, allocation)

    print("\n============================")
    print(explanation)
    print("\nMarket trend (very simple signals):")
    for t in trends:
        print(f"- {t['symbol']}: trend={t['trend']}, {t['comment']}")
    print("============================\n")


if __name__ == "__main__":
    main()
