import asyncpg


async def log_user_conversion_status(
    user_id: str,
    insurance_id: str,
    status: str,
    pool: asyncpg.Pool,
    mock_api,
) -> str:
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO conversions (user_id, insurance_id, status) VALUES ($1, $2, $3)",
            user_id,
            insurance_id,
            status,
        )

    await mock_api.post_conversion(user_id, insurance_id, status)

    if status == "bought":
        return (
            f"¡Excelente! He registrado su compra del seguro {insurance_id}. "
            f"Un asesor de Colsubsidio se pondrá en contacto para finalizar los detalles. "
            f"¡Gracias por confiar en nosotros!"
        )
    return (
        f"He registrado que no está interesado en el seguro {insurance_id} por ahora. "
        f"No hay problema, si cambia de opinión aquí estaré para ayudarle."
    )
