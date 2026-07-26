import json

import asyncpg

from src.llm.client import LLMClient

EXTRACTION_PROMPT = """Eres un extractor de perfil de usuario. Analiza el siguiente mensaje y el perfil actual del usuario para extraer cualquier información nueva sobre el usuario relevante para la venta de seguros.

## Atributos a extraer (solo si aparecen EXPLÍCITAMENTE en el mensaje):
- age: edad en años (número)
- has_car: si tiene carro (booleano)
- has_pets: si tiene mascotas (booleano)
- has_children: si tiene hijos (booleano)
- is_homeowner: si es propietario de vivienda (booleano)
- is_employed: si está empleado (booleano)
- interests: intereses específicos en seguros (string o array)
- marital_status: estado civil (soltero, casado, unión_libre, divorciado, viudo)
- dependents: número de personas que dependen económicamente (número)
- budget_range: presupuesto mensual aproximado en COP (string: bajo/medio/alto)
- name: nombre de la persona (string)
- location: ciudad o región (string)

## Instrucciones
1. Extrae SOLO información que aparezca explícitamente en el mensaje. NO infieras.
2. Retorna ÚNICAMENTE un objeto JSON con los atributos encontrados.
3. No incluyas campos que no aparecen en el mensaje.
4. Si no hay nueva información que no esté ya en el perfil actual, retorna {{}}.
5. El JSON debe tener solo atributos nuevos o actualizados.

## Perfil actual del usuario:
{current_profile}

## Mensaje del usuario:
{user_message}

## JSON de salida (solo el JSON, sin texto adicional):"""

SEED_PROMPT = """Eres un extractor de perfil de usuario. Analiza la siguiente descripción y extrae los atributos del usuario relevantes para la venta de seguros.

## Atributos a extraer:
- age: edad en años (número)
- has_car: si tiene carro (booleano)
- has_pets: si tiene mascotas (booleano)
- has_children: si tiene hijos (booleano)
- is_homeowner: si es propietario de vivienda (booleano)
- is_employed: si está empleado (booleano)
- interests: intereses específicos en seguros (string o array)
- marital_status: estado civil (soltero, casado, unión_libre, divorciado, viudo)
- dependents: número de personas que dependen económicamente (número)
- budget_range: presupuesto mensual aproximado en COP (string: bajo/medio/alto)
- location: ciudad o región (string)
- profession: profesión u oficio (string)

## Instrucciones
1. Extrae SOLO información que aparezca explícitamente en la descripción. NO infieras.
2. Retorna ÚNICAMENTE un objeto JSON con los atributos encontrados.
3. No incluyas campos que no aparecen en la descripción.
4. El JSON debe tener solo los atributos extraídos.

## Descripción del usuario:
{profile_text}

## JSON de salida (solo el JSON, sin texto adicional):"""


class ProfileService:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    async def extract_and_update(
        self, user_id: str, message: str, pool: asyncpg.Pool
    ) -> dict:
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT profile FROM user_profiles WHERE user_id = $1", user_id
            )

        current_profile = {}
        if row is not None:
            current_profile = (
                json.loads(row["profile"])
                if isinstance(row["profile"], str)
                else row["profile"]
            )

        extraction_prompt = EXTRACTION_PROMPT.format(
            current_profile=json.dumps(current_profile, ensure_ascii=False, indent=2),
            user_message=message,
        )

        try:
            response = await self._llm.complete(
                messages=[
                    {"role": "system", "content": extraction_prompt},
                    {"role": "user", "content": message},
                ],
                tools=None,
            )
        except Exception as e:  # noqa: BLE001
            print(f"[profile_service] LLM call failed in extract_and_update: {e}")
            return {}

        raw = response.choices[0].message.content or ""
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            json_str = raw[start:end] if start >= 0 and end > start else "{}"
            extracted = json.loads(json_str)
        except json.JSONDecodeError:
            return {}

        if not extracted:
            return {}

        merged = {**current_profile, **extracted}

        binnacle_entry = {
            "timestamp": __import__("datetime").datetime.now().isoformat(),
            "event": f"Extraídos atributos: {json.dumps(extracted, ensure_ascii=False)}",
        }

        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO user_profiles (user_id, profile, binnacle) VALUES ($1, $2, $3) "
                "ON CONFLICT (user_id) DO UPDATE SET profile = $2, binnacle = user_profiles.binnacle || $4::jsonb, updated_at = NOW()",
                user_id,
                json.dumps(merged, ensure_ascii=False),
                json.dumps([binnacle_entry], ensure_ascii=False),
                json.dumps([binnacle_entry], ensure_ascii=False),
            )

        return extracted

    async def seed_from_paragraph(
        self, user_id: str, profile_text: str, name: str | None, pool: asyncpg.Pool
    ) -> dict:
        seed_prompt = SEED_PROMPT.format(profile_text=profile_text)

        try:
            response = await self._llm.complete(
                messages=[
                    {"role": "system", "content": seed_prompt},
                    {"role": "user", "content": profile_text},
                ],
                tools=None,
            )
        except Exception as e:  # noqa: BLE001
            print(f"[profile_service] LLM call failed in seed_from_paragraph: {e}")
            return {}

        raw = response.choices[0].message.content or ""
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            json_str = raw[start:end] if start >= 0 and end > start else "{}"
            extracted = json.loads(json_str)
        except json.JSONDecodeError:
            return {}

        if name:
            extracted["name"] = name

        if not extracted:
            return {}

        binnacle_entry = {
            "timestamp": __import__("datetime").datetime.now().isoformat(),
            "event": f"Perfil inicial sembrado desde branding: {json.dumps(extracted, ensure_ascii=False)}",
        }

        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO user_profiles (user_id, profile, binnacle) VALUES ($1, $2, $3) "
                "ON CONFLICT (user_id) DO UPDATE SET profile = user_profiles.profile || $2::jsonb, "
                "binnacle = user_profiles.binnacle || $4::jsonb, updated_at = NOW()",
                user_id,
                json.dumps(extracted, ensure_ascii=False),
                json.dumps([binnacle_entry], ensure_ascii=False),
                json.dumps([binnacle_entry], ensure_ascii=False),
            )

        return extracted
