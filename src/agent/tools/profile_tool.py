from src.services.profile_service import ProfileService


async def extract_and_update_profile(
    user_id: str,
    message: str,
    pool,
    profile_service: ProfileService,
) -> str:
    extracted = await profile_service.extract_and_update(user_id, message, pool)
    if extracted:
        traits_str = ", ".join(f"{k}={v}" for k, v in extracted.items())
        return f"Perfil actualizado con: {traits_str}"
    return "No se encontró nueva información de perfil en este mensaje."
