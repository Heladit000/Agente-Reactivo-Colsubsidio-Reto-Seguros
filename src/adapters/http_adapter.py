import traceback

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.db.connection import get_pool
from src.llm.client import LLMClient
from src.mock_api.client import MockAPIClient
from src.services.chat_service import ChatService


class ChatRequest(BaseModel):
    message: str
    channel: str = "terminal"


class ChatResponse(BaseModel):
    response: str


class UserCreateRequest(BaseModel):
    phone_number: str | None = None
    email: str | None = None
    name: str | None = None
    channel: str = "terminal"


class UserCreateResponse(BaseModel):
    user_id: str


class BrandingConversationRequest(BaseModel):
    channel: str = "whatsapp"
    profile_text: str
    name: str | None = None
    phone: str | None = None
    email: str | None = None


class BrandingConversationResponse(BaseModel):
    user_id: str
    message: str
    is_returning_user: bool


def create_router(llm: LLMClient, mock_api: MockAPIClient):
    router = APIRouter(prefix="/api", tags=["chat"])

    async def get_pool_dep():
        return await get_pool()

    async def get_chat_service(pool=Depends(get_pool_dep)):  # noqa: B008
        return ChatService(pool, llm, mock_api)

    @router.post("/chat/{user_id}", response_model=ChatResponse)
    async def chat(user_id: str, req: ChatRequest, svc: ChatService = Depends(get_chat_service)):  # noqa: B008
        try:
            response = await svc.process_message(user_id, req.message, channel=req.channel)
            return ChatResponse(response=response)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))

    @router.post("/users", response_model=UserCreateResponse)
    async def create_user(req: UserCreateRequest, svc: ChatService = Depends(get_chat_service)):  # noqa: B008
        if req.phone_number:
            user_id = await svc.get_or_create_user(req.phone_number, channel=req.channel, name=req.name)
        elif req.email:
            user_id = await svc.get_or_create_user(req.email, channel=req.channel, name=req.name)
        else:
            user_id = await svc.create_user()
        return UserCreateResponse(user_id=user_id)

    @router.post("/branding-conversation", response_model=BrandingConversationResponse)
    async def branding_conversation(
        req: BrandingConversationRequest,
        svc: ChatService = Depends(get_chat_service),  # noqa: B008
    ):
        try:
            print(f"[branding] START channel={req.channel} name={req.name} phone={req.phone} email={req.email}")
            print(f"[branding] profile_text={req.profile_text[:120]}...")
            result = await svc.start_branding_conversation(
                channel=req.channel,
                profile_text=req.profile_text,
                name=req.name,
                phone=req.phone,
                email=req.email,
            )
            print(f"[branding] OK user_id={result.get('user_id')} msg_len={len(result.get('message', ''))}")
            return BrandingConversationResponse(**result)
        except Exception as e:  # noqa: BLE001
            tb = traceback.format_exc()
            print(f"[branding] ERROR: {e}")
            print(f"[branding] TRACEBACK:\n{tb}")
            raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")

    @router.post("/branding-conversation/deliver")
    async def branding_deliver(
        req: BrandingConversationRequest,
        svc: ChatService = Depends(get_chat_service),  # noqa: B008
    ):
        try:
            result = await svc.start_branding_conversation(
                channel=req.channel,
                profile_text=req.profile_text,
                name=req.name,
                phone=req.phone,
                email=req.email,
            )
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))

        ch = req.channel or "whatsapp"
        svc_port = 8002 if ch == "email" else 8001
        recipient = req.email if ch == "email" else req.phone
        delivery_status = "skipped"
        delivery_detail = ""

        if recipient:
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    r = await client.post(
                        f"http://localhost:{svc_port}/send",
                        json={"recipient": recipient, "message": result["message"]},
                    )
                    delivery_data = r.json()
                    delivery_status = delivery_data.get("status", "unknown")
                    delivery_detail = delivery_data.get("detail", "")
            except Exception as e:  # noqa: BLE001
                delivery_status = "error"
                delivery_detail = str(e)

        return {
            **result,
            "delivery": {"status": delivery_status, "detail": delivery_detail},
        }

    @router.get("/profile/{user_id}")
    async def get_profile(user_id: str, svc: ChatService = Depends(get_chat_service)):  # noqa: B008
        profile = await svc.get_profile(user_id)
        return profile

    @router.get("/conversions/{user_id}")
    async def get_conversions(user_id: str, svc: ChatService = Depends(get_chat_service)):  # noqa: B008
        conversions = await svc.get_conversions(user_id)
        return {"conversions": conversions}

    @router.get("/catalog")
    async def get_catalog(category: str | None = None):
        return {"catalog": await mock_api.get_catalog(category)}

    return router
