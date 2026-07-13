from fastapi import APIRouter, Depends

from app.config import get_settings
from app.models import User
from app.security import get_current_user
from app.stub_payload import me_response_for_telegram

router = APIRouter()


@router.get("/me", summary="Данные для первого рендера mini app (stub, без Marzban)")
async def get_me(user: User = Depends(get_current_user)) -> dict:
    settings = get_settings()
    return me_response_for_telegram(
        user.telegram_id, settings.public_bot_username
    )
