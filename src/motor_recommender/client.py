"""
Motor recommendation client — calls the seguros_colsubsidio motor API.

The motor runs as a separate service (services/motor/server.py on port 8003).
This module maps the agent's internal profile format to the 14-field contract
expected by the motor, calls POST /recomendar, and converts the result back
to the format expected by get_recommendation_triangulation.
"""

import os
from typing import Any

import httpx

from src.config import config

MOTOR_URL = os.getenv("MOTOR_URL", "http://localhost:8003")

# Mapping from agent profile fields → motor perfil fields
# The motor needs: necesidad, edad, ciudad, rango_salarial, tipo_vivienda,
# tiene_dependientes, num_dependientes, estado_civil, usa_drogueria,
# usa_hoteles, usa_agencias, tiene_mascota, tipo_mascota, tipo_vehiculo
# See: services/motor/apuntes/contrato_campos_motor.md

_RANGO_SALARIAL_MAP = {
    "bajo": "1_1.5",
    "medio": "2_3",
    "alto": "6_8",
}

_NECESIDAD_FROM_INTEREST = {
    "seguro de vida": "familia",
    "vida": "familia",
    "salud": "salud",
    "hogar": "hogar",
    "carro": "movilidad",
    "auto": "movilidad",
    "moto": "movilidad",
    "mascotas": "mascotas",
    "mascota": "mascotas",
    "perro": "mascotas",
    "gato": "mascotas",
    "crédito": "credito",
    "credito": "credito",
    "deudor": "credito",
    "familia": "familia",
    "movilidad": "movilidad",
}

_VEHICULO_MAP = {
    "moto": "moto",
    "carro": "carro",
    "auto": "carro",
    "bici": "bici",
    "bicicleta": "bici",
}


def _profile_to_motor(agent_profile: dict[str, Any]) -> dict[str, Any]:
    """Convert agent profile dict to motor's 14-field perfil dict."""
    interests = agent_profile.get("interests", "")
    if isinstance(interests, list):
        interests = interests[0] if interests else ""
    interests_lower = str(interests).lower()

    # Determine the primary necesidad from interests
    necesidad = "familia"  # default
    for keyword, need in _NECESIDAD_FROM_INTEREST.items():
        if keyword in interests_lower:
            necesidad = need
            break

    # Age
    age = agent_profile.get("age")
    if age is None or not isinstance(age, (int, float)):
        age = 30  # sensible default

    # Budget → rango_salarial
    budget = str(agent_profile.get("budget_range", "")).lower()
    rango_salarial = _RANGO_SALARIAL_MAP.get(budget, "2_3")

    # City
    location = agent_profile.get("location", "Bogotá")
    if isinstance(location, str) and location.strip():
        ciudad = location.strip()
    else:
        ciudad = "Bogotá"

    # Housing
    is_homeowner = agent_profile.get("is_homeowner", False)
    tipo_vivienda = "propia" if is_homeowner else "arrendada"

    # Dependents
    has_children = agent_profile.get("has_children", False)
    dependents = agent_profile.get("dependents", 0)
    if isinstance(dependents, bool):
        dependents = 1 if dependents else 0
    tiene_dependientes = has_children or (isinstance(dependents, (int, float)) and dependents > 0)
    num_dependientes = max(0, min(4, int(dependents or 0)))

    # Marital status
    marital = str(agent_profile.get("marital_status", "")).lower()
    estado_civil_map = {
        "soltero": "soltero", "single": "soltero",
        "casado": "casado", "married": "casado",
        "unión libre": "union_libre", "union_libre": "union_libre",
        "divorciado": "divorciado", "divorced": "divorciado",
        "viudo": "viudo", "widowed": "viudo",
    }
    estado_civil = estado_civil_map.get(marital, "soltero")

    # Pets
    has_pets = agent_profile.get("has_pets", False)
    tiene_mascota = bool(has_pets)
    tipo_mascota = "perro" if tiene_mascota else None

    # Vehicle
    profession = str(agent_profile.get("profession", "")).lower()
    tipo_vehiculo = "ninguno"
    if "moto" in profession or "motociclista" in profession:
        tipo_vehiculo = "moto"
    elif "carro" in profession or "conductor" in profession:
        tipo_vehiculo = "carro"

    # Employment
    is_employed = agent_profile.get("is_employed", True)

    return {
        "necesidad": necesidad,
        "edad": int(age),
        "ciudad": ciudad,
        "rango_salarial": rango_salarial,
        "tipo_vivienda": tipo_vivienda,
        "tiene_dependientes": tiene_dependientes,
        "num_dependientes": num_dependientes,
        "estado_civil": estado_civil,
        "usa_drogueria": False,      # default — agent can't extract this yet
        "usa_hoteles": False,
        "usa_agencias": False,
        "tiene_mascota": tiene_mascota,
        "tipo_mascota": tipo_mascota,
        "tipo_vehiculo": tipo_vehiculo,
    }


def _motor_result_to_triangulation(
    motor_result: dict[str, Any],
    user_id: str,
) -> list[dict[str, Any]]:
    """Convert motor's /recomendar response to the format expected by get_recommendation_triangulation."""
    recs = motor_result.get("recomendaciones", [])
    if not recs:
        return []

    formatted = []
    for rec in recs:
        score = rec.get("score", 0)
        # Normalize: motor scores can exceed 1.0 due to bonuses
        normalized_score = round(min(max(score, 0.0), 1.0), 2)
        formatted.append({
            "insurance_id": rec["producto_id"],
            "score": normalized_score,
            "tags": [rec.get("razon", "")[:80]],
            "hook": f"{rec['nombre']} — {rec.get('confianza', 'media')}",
            "reasoning": rec.get("razon", ""),
            "confianza": rec.get("confianza", "media"),
            "categoria": rec.get("categoria", ""),
            "es_necesidad_declarada": rec.get("es_necesidad_declarada", False),
        })
    return formatted


async def get_recommendations(
    agent_profile: dict[str, Any],
    user_id: str = "",
) -> list[dict[str, Any]]:
    """Call the motor API and return triangulation-format recommendations."""
    motor_perfil = _profile_to_motor(agent_profile)
    motor_perfil["id_interno"] = user_id or "unknown"
    motor_perfil["id_contacto"] = None
    motor_perfil["canal"] = "whatsapp"

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                f"{MOTOR_URL}/recomendar",
                json=motor_perfil,
            )
            if r.status_code == 200:
                result = r.json()
                return _motor_result_to_triangulation(result, user_id)
            else:
                print(f"[motor_client] Motor API returned {r.status_code}: {r.text[:200]}")
                return []
    except Exception as e:  # noqa: BLE001
        print(f"[motor_client] Motor API call failed: {e}")
        return []


async def health_check() -> bool:
    """Check if the motor API is reachable."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{MOTOR_URL}/salud")
            return r.status_code == 200
    except Exception:
        return False
