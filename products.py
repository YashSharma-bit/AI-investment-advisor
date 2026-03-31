# products.py

PRODUCTS = [
    # -------- Low risk / conservative ----------
    {
        "name": "Example Liquid Fund",
        "code": "LIQUID_EX",
        "type": "mutual_fund",
        "region": "india",
        "risk": "low",
        "strategy": ["capital_preservation", "income"],
        "sector": "multi",
        "notes": "Short duration debt for parking cash; lower volatility.",
    },
    {
        "name": "Example Short-Term Debt Fund",
        "code": "DEBT_ST_EX",
        "type": "mutual_fund",
        "region": "india",
        "risk": "low",
        "strategy": ["income"],
        "sector": "bonds",
        "notes": "Focuses on short-term government and corporate bonds.",
    },

    # -------- Medium risk / balanced ----------
    {
        "name": "Example Nifty 50 Index Fund",
        "code": "NIFTY50_IDX_EX",
        "type": "index_fund",
        "region": "india",
        "risk": "medium",
        "strategy": ["core_equity", "long_term_growth"],
        "sector": "multi",
        "notes": "Tracks top 50 Indian companies; core equity holding.",
    },
    {
        "name": "Example Hybrid Aggressive Fund",
        "code": "HYBRID_AGG_EX",
        "type": "mutual_fund",
        "region": "india",
        "risk": "medium",
        "strategy": ["balanced", "growth"],
        "sector": "multi",
        "notes": "Mix of equity and debt; smoother ride than pure equity.",
    },

    # -------- High risk / aggressive ----------
    {
        "name": "Example Nifty Next 50 Index Fund",
        "code": "NIFTYNEXT50_IDX_EX",
        "type": "index_fund",
        "region": "india",
        "risk": "high",
        "strategy": ["momentum", "growth"],
        "sector": "multi",
        "notes": "Next 50 large/mid caps; higher growth, higher volatility.",
    },
    {
        "name": "Example Midcap Index Fund",
        "code": "MIDCAP_IDX_EX",
        "type": "index_fund",
        "region": "india",
        "risk": "high",
        "strategy": ["growth"],
        "sector": "multi",
        "notes": "Mid-sized companies; aggressive long-term play.",
    },
    {
        "name": "Example IT Sector ETF",
        "code": "IT_SECTOR_ETF_EX",
        "type": "etf",
        "region": "india",
        "risk": "high",
        "strategy": ["sector_tilt"],
        "sector": "IT",
        "notes": "Concentrated exposure to IT; very volatile.",
    },
]


def get_products_for_profile(
    risk_level: str,
    preferred_strategy: str | None = None,
    max_count: int = 4,
):
    """
    Filter products roughly by risk + strategy.
    preferred_strategy can be:
      - 'income'
      - 'balanced'
      - 'growth'
      - 'momentum'
      - 'sector_tilt'
      - 'core_equity'
      - 'capital_preservation'
    """
    risk_level = risk_level.lower()
    filtered = []

    for p in PRODUCTS:
        if p["risk"] != risk_level:
            continue

        if preferred_strategy:
            if preferred_strategy not in p["strategy"]:
                continue

        filtered.append(p)

    if not filtered:
        for p in PRODUCTS:
            if p["risk"] == risk_level:
                filtered.append(p)

    return filtered[:max_count]
