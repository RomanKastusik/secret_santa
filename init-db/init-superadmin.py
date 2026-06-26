"""
Создание суперадмина через обычный OTP flow.
Использует OTP_CHEAT_CODE из окружения.
Вызывается из lifespan User Service если AUTO_CREATE_SUPERADMIN=true.
"""
import asyncio
import logging
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def create_superadmin():
    """Создание суперадмина через register → verify-otp → assign role."""
    import httpx

    base_url = os.getenv("USER_SERVICE_URL", "http://localhost:8001")
    phone = os.getenv("SUPERADMIN_PHONE", "+375****7304")
    password = os.getenv("SUPERADMIN_PASSWORD", "admin123")
    cheat_code = os.getenv("OTP_CHEAT_CODE")

    if not cheat_code:
        logger.warning("OTP_CHEAT_CODE не задан — пропускаем создание суперадмина")
        return

    async with httpx.AsyncClient() as client:
        # Шаг 1: Регистрация
        resp = await client.post(
            f"{base_url}/api/users/register",
            json={"phone": phone, "password": password},
        )
        if resp.status_code not in (200, 201):
            logger.warning(f"Регистрация не удалась: {resp.status_code} {resp.text[:200]}")
            return
        logger.info(f"Суперадмин {phone} зарегистрирован")

        # Шаг 2: Подтверждение OTP через чит-код
        resp = await client.post(
            f"{base_url}/api/users/verify-otp",
            json={"phone": phone, "otp_code": cheat_code},
        )
        if resp.status_code != 200:
            logger.warning(f"Подтверждение OTP не удалось: {resp.status_code} {resp.text[:200]}")
            return
        logger.info("OTP подтверждён, токены получены")

        # Шаг 3: Получаем профиль чтобы узнать user_id
        token = resp.json()["access_token"]
        resp = await client.get(
            f"{base_url}/api/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code != 200:
            logger.warning(f"Не удалось получить профиль: {resp.status_code}")
            return
        user_id = resp.json()["id"]

        # Шаг 4: Назначаем роль SUPERADMIN
        resp = await client.post(
            f"{base_url}/api/users/{user_id}/roles",
            headers={"Authorization": f"Bearer {token}"},
            json={"role_name": "SUPERADMIN"},
        )
        if resp.status_code not in (200, 201):
            logger.warning(f"Назначение роли не удалось: {resp.status_code} {resp.text[:200]}")
            return

        logger.info(f"✅ Суперадмин создан: {phone} / {password}")


if __name__ == "__main__":
    asyncio.run(create_superadmin())
