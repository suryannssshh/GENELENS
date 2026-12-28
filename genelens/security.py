"""Single-process public beta resource guard; no sequence retention."""
import asyncio
from time import monotonic
from collections import deque
from starlette.responses import JSONResponse

HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "strict-transport-security": "max-age=31536000",
    "content-security-policy": "default-src 'self'; script-src 'self' https://3dmol.org; style-src 'self' 'unsafe-inline'; connect-src 'self' https://files.rcsb.org; img-src 'self' data: blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
}
class PublicGuard:
    def __init__(self, app):
        self.app = app
        self.recent = deque()
        self.external = deque()
        self.active = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        api = path.startswith("/api/")
        async def secured(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers.extend((k.encode(), v.encode()) for k,v in HEADERS.items())
                if api: headers.append((b"cache-control", b"no-store"))
            await send(message)
        async def reject(code, detail):
            await JSONResponse({"detail":detail}, status_code=code)(scope, receive, secured)
        if not api or path == "/api/health":
            return await self.app(scope, receive, secured)
        now = monotonic()
        for queue in (self.recent, self.external):
            while queue and now-queue[0]>=60: queue.popleft()
        remote = path.startswith(("/api/blast","/api/structure","/api/linked-variants","/api/genes","/api/reference","/api/publications","/api/variants"))
        if len(self.recent)>=120 or self.active>=6 or (remote and len(self.external)>=20):
            return await reject(429,"Public beta capacity reached; retry later.")
        self.recent.append(now)
        if remote: self.external.append(now)
        self.active += 1
        try:
            if scope["method"] in ("POST","PUT","PATCH"):
                limit = 1000000 if path=="/api/structure-difference" else 100000
                deadline = monotonic()+10
                body = bytearray()
                while True:
                    try: message = await asyncio.wait_for(receive(), timeout=max(0,deadline-monotonic()))
                    except asyncio.TimeoutError: return await reject(408,"Request timed out.")
                    if message["type"]=="http.disconnect": return
                    chunk=message.get("body",b"")
                    if len(body)+len(chunk)>limit: return await reject(413,"Request too large.")
                    body.extend(chunk)
                    if not message.get("more_body"): break
                delivered=False
                async def replay():
                    nonlocal delivered
                    if not delivered:
                        delivered=True
                        return {"type":"http.request","body":bytes(body),"more_body":False}
                    return await receive()
                return await self.app(scope,replay,secured)
            return await self.app(scope,receive,secured)
        finally:
            self.active -= 1
