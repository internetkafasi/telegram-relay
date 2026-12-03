"""
Telegram Bot API relay with IP allowlist.

Env:
    TELEGRAM_UPSTREAM=https://api.telegram.org
    RELAY_ALLOWLIST_IPS=87.107.129.20,1.2.3.4   (comma/space separated)
"""
import os

import aiohttp
from fastapi import FastAPI, Request, Response


UPSTREAM = os.environ.get(
    "TELEGRAM_UPSTREAM",
    "https://api.telegram.org",
).rstrip("/")

ALLOWLIST = {
    ip.strip()
    for ip in os.environ.get(
        "RELAY_ALLOWLIST_IPS", ""
    ).replace(",", " ").split()
    if ip.strip()
}


app = FastAPI()


def client_ip(request: Request) -> str:
    # Railway/edge proxies set X-Forwarded-For; take the first (original client).
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    real = request.headers.get("x-real-ip", "")
    if real:
        return real.strip()
    if request.client:
        return request.client.host
    return ""


@app.middleware("http")
async def allowlist_middleware(request: Request, call_next):
    if ALLOWLIST and request.url.path != "/relay-health":
        ip = client_ip(request)
        if ip not in ALLOWLIST:
            return Response(
                content='{"ok":false,"error":"forbidden"}',
                status_code=403,
                media_type="application/json",
            )
    return await call_next(request)


@app.get("/relay-health")
async def health():
    return {"ok": True}


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST"],
)
async def relay(path: str, request: Request):

    body = await request.body()

    headers = {}
    content_type = request.headers.get("content-type")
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
            timeout=aiohttp.ClientTimeout(total=60),
        ) as upstream:
            content = await upstream.read()
            return Response(
                content=content,
                status_code=upstream.status,
                media_type=upstream.headers.get("Content-Type"),
            )