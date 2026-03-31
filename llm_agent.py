# llm_agent.py

import os
from openai import OpenAI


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
