import json


async def get_recommendation_triangulation(user_id: str, pool, mock_api) -> str:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT profile FROM user_profiles WHERE user_id = $1", user_id
        )
    if row is None:
        profile = {}
    else:
        profile = (
            json.loads(row["profile"])
            if isinstance(row["profile"], str)
            else row["profile"]
        )

    recommendations = await mock_api.get_recommendations(profile, top_n=3)
    if not recommendations:
        return (
            "No hay datos de hipótesis para este perfil. "
            "Pregunta al usuario sobre sus intereses y necesidades "
            "para generar una recomendación personalizada."
        )

    lines = ["## Hipótesis de Recomendación (top 3 por score)"]
    for i, rec in enumerate(recommendations, 1):
        reasoning = rec.get("reasoning", [])
        tags = ", ".join(reasoning) if reasoning else "perfil general"
        lines.append(
            f"{i}. [{rec['insurance_id']}] "
            f"score={rec.get('score', 0):.2f} | tags: {tags}\n"
            f"   hook: {rec.get('hook', '')}"
        )

    return "\n".join(lines)
