"""
Telegram Bot API relay.

Deploy this tiny app outside Iran (Vercel / Railway / Fly.io / a VPS).
The bot on the Iran server sends all Bot API requests to this relay;
this relay forwards them to api.telegram.org and returns the response.

Usage:
    uvicorn relay:app --host 0.0.0.0 --port 9000

Environment:
    TELEGRAM_UPSTREAM=https://api.telegram.org   (optional)
"""
import os

import aiohttp
from fastapi import FastAPI, Request, Response


UPSTREAM = os.environ.get(
    "TELEGRAM_UPSTREAM",
    "https://api.telegram.org",
).rstrip("/")

app = FastAPI()


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST"],
)
async def relay(path: str, request: Request):

    body = await request.body()

    headers = {}
    content_type = request.headers.get(
        "content-type"
    )
    if content_type:
        headers["Content-Type"] = content_type

    url = f"{UPSTREAM}/{path}"

    async with aiohttp.ClientSession() as session:

        async with session.request(
            request.method,
            url,
            data=body if body else None,
            params=dict(request.query_params),
            headers=headers,
            timeout=aiohttp.ClientTimeout(
                total=60
            ),
        ) as upstream:

            content = await upstream.read()

            return Response(
                content=content,
                status_code=upstream.status,
                media_type=upstream.headers.get(
                    "Content-Type"
                ),
            )


@app.get("/relay-health")
async def health():
    return {"ok": True}
