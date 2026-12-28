"""Single-process public beta resource guard; no sequence retention."""

import asyncio
import re
from time import monotonic
from collections import deque
from starlette.responses import JSONResponse

HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "strict-transport-security": "max-age=31536000",
    "content-security-policy": "default-src 'self'; script-src 'self'; script-src-attr 'none'; style-src 'self' 'unsafe-inline'; connect-src 'self' https://files.rcsb.org; img-src 'self' data: blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
}


class PublicGuard:
    def __init__(self, app):
        self.app = app
        self.recent = deque()
        self.external = deque()
        self.tabs = deque()
        self.active = 0
        self.active_external = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        api = path.startswith("/api/")
        started = False

        async def secured(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = message.setdefault("headers", [])
                headers.extend((k.encode(), v.encode()) for k, v in HEADERS.items())
                if api or path in {"/", "/static/index.html"}:
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        async def reject(code, detail):
            headers = {"Retry-After": "60"} if code == 429 else {}
            await JSONResponse({"detail": detail}, status_code=code, headers=headers)(
                scope, receive, secured
            )

        async def respond(source):
            try:
                await self.app(scope, source, secured)
            except Exception as exc:
                if started:
                    raise
                # Keep request contents, identifiers and exception text out of production logs.
                import logging

                logging.getLogger(__name__).error(
                    "Request failed (%s)", type(exc).__name__
                )
                await reject(500, "Request failed. Please try again later.")

        if not api or path == "/api/health":
            return await respond(receive)
        now = monotonic()
        for queue in (self.recent, self.external):
            while queue and now - queue[0] >= 60:
                queue.popleft()
        remote = path in {
            "/api/blast",
            "/api/structure-matches",
            "/api/linked-variants",
            "/api/genes",
            "/api/reference",
            "/api/publications",
            "/api/variants",
        } or path.startswith(("/api/blast/", "/api/structure/"))
        # Advisory fairness only. Never rely on client headers for the global limits.
        while self.tabs and now - self.tabs[0][0] >= 60:
            self.tabs.popleft()
        tab = dict(scope.get("headers", ())).get(b"x-genelens-tab", b"")
        if re.fullmatch(rb"[0-9a-f]{32}", tab):
            calls = [external for _, key, external in self.tabs if key == tab]
            if len(calls) >= 30 or (remote and sum(calls) >= 8):
                return await reject(429, "Tab limit reached. Please wait one minute.")
        else:
            tab = None
        if (
            len(self.recent) >= 120
            or self.active >= 6
            or (remote and (len(self.external) >= 20 or self.active_external >= 3))
        ):
            return await reject(429, "Public beta capacity reached; retry later.")
        self.recent.append(now)
        if tab:
            self.tabs.append((now, tab, remote))
        if remote:
            self.external.append(now)
            self.active_external += 1
        self.active += 1
        try:
            if scope["method"] in ("POST", "PUT", "PATCH"):
                limit = 1000000 if path == "/api/structure-difference" else 100000
                deadline = monotonic() + 10
                body = bytearray()
                while True:
                    try:
                        message = await asyncio.wait_for(
                            receive(), timeout=max(0, deadline - monotonic())
                        )
                    except asyncio.TimeoutError:
                        return await reject(408, "Request timed out.")
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(body) + len(chunk) > limit:
                        return await reject(413, "Request too large.")
                    body.extend(chunk)
                    if not message.get("more_body"):
                        break
                delivered = False

                async def replay():
                    nonlocal delivered
                    if not delivered:
                        delivered = True
                        return {
                            "type": "http.request",
                            "body": bytes(body),
                            "more_body": False,
                        }
                    return await receive()

                return await respond(replay)
            return await respond(receive)
        finally:
            self.active -= 1
            if remote:
                self.active_external -= 1
