"""Sincroniza usuarios y cursos desde la API externa administrativa de Tajamar."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.auth_service import sincronizar_todos_usuarios_externos


async def main() -> None:
    if not settings.external_sync_username or not settings.external_sync_password:
        raise SystemExit("Configura EXTERNAL_SYNC_USERNAME y EXTERNAL_SYNC_PASSWORD.")

    async with httpx.AsyncClient(timeout=settings.external_auth_timeout) as client:
        base = settings.external_api_base_url.rstrip("/")
        login = await client.post(
            f"{base}/api/Auth/Login",
            json={
                "userName": settings.external_sync_username,
                "password": settings.external_sync_password,
            },
        )
        login.raise_for_status()
        token = login.json().get("response")
        if not token:
            raise SystemExit("La API externa no devolvió el token administrativo.")

        with SessionLocal() as db:
            resultado = await sincronizar_todos_usuarios_externos(db, token)

    print(
        f"Sincronización completada: {resultado['usuarios']} usuarios, "
        f"{resultado['cursos']} cursos, {resultado['asignaciones']} asignaciones nuevas."
    )


if __name__ == "__main__":
    asyncio.run(main())
