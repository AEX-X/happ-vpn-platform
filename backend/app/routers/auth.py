from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_session
from app.models import User
from app.security import create_access_token
from app.telegram_webapp import (
    telegram_user_from_init,
    validate_telegram_webapp_init_data,
)

router = APIRouter()


class TelegramAuthBody(BaseModel):
    init_data: str | None = Field(None, description="Telegram.WebApp.initData")
    telegram_id: int | None = Field(
        None, description="Только при HAPP_DEV_MODE=true, без Telegram"
    )


@router.post("/telegram", summary="Вход по WebApp initData или dev telegram_id")
async def auth_telegram(
    body: TelegramAuthBody,
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    settings = get_settings()
    tg_id: int | None = None
    username: str | None = None
    first_name: str | None = None

    if body.init_data:
        if not settings.bot_token:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="BOT_TOKEN не задан: проверка init_data невозможна",
            )
        parsed = validate_telegram_webapp_init_data(
            body.init_data, settings.bot_token
        )
        if not parsed:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, detail="Неверная подпись init_data"
            )
        user_data = telegram_user_from_init(parsed)
        if not user_data or "id" not in user_data:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="В init_data нет user",
            )
        tg_id = int(user_data["id"])
        username = user_data.get("username")
        first_name = user_data.get("first_name")
    elif settings.happ_dev_mode and body.telegram_id is not None:
        tg_id = body.telegram_id
    else:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Нужен init_data или (HAPP_DEV_MODE и telegram_id)",
        )

    result = await session.execute(
        select(User).where(User.telegram_id == tg_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            telegram_id=tg_id,
            username=username,
            first_name=first_name,
        )
        session.add(user)
    else:
        if username is not None:
            user.username = username
        if first_name is not None:
            user.first_name = first_name
    await session.commit()

    token = create_access_token(tg_id)
    return {"access_token": token, "token_type": "bearer"}
