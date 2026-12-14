import asyncio

import httpx

from app.main import app


def test_health():
    async def probe():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.get("/healthz")

    response = asyncio.run(probe())
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "bank": "SIMULATED"}
