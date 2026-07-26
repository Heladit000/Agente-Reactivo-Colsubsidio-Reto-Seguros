import json
from typing import Any


async def get_recommendation_triangulation(user_id: str, pool, mock_api) -> str:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT profile FROM user_profiles WHERE user_id = $1", user_id
        )
    if row is None:
        profile: dict[str, Any] = {}
    else:
        profile = (
            json.loads(row["profile"])
            if isinstance(row["profile"], str)
            else row["profile"]
        )

    # Try the real motor first; fall back to mock rules if unreachable
    recommendations = await _try_motor_recommendations(profile, user_id)
    if not recommendations:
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
        if isinstance(reasoning, str):
            reasoning = [reasoning]
        tags = ", ".join(reasoning) if reasoning else "perfil general"
        lines.append(
            f"{i}. [{rec['insurance_id']}] "
            f"score={rec.get('score', 0):.2f} | tags: {tags}\n"
            f"   hook: {rec.get('hook', '')}"
        )
        # Include the full reasoning from the motor when available
        if rec.get("confianza"):
            lines[-1] += f" | confianza: {rec['confianza']}"

    return "\n".join(lines)


async def _try_motor_recommendations(
    profile: dict[str, Any], user_id: str
) -> list[dict[str, Any]]:
    """Try the real recommendation motor; return [] on any failure."""
    try:
        from src.motor_recommender.client import get_recommendations

        return await get_recommendations(profile, user_id)
    except Exception:
        return []
