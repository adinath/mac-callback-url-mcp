"""Local HTTP server that receives x-callback-url callbacks."""

import asyncio
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse


@dataclass
class CallbackResult:
    status: str  # "success" | "error" | "cancel"
    params: dict[str, str] = field(default_factory=dict)


class CallbackServer:
    """Async HTTP server that resolves Futures when x-callback-url apps call back."""

    def __init__(self) -> None:
        self._port: int = 0
        self._server: asyncio.Server | None = None
        self._pending: dict[str, asyncio.Future[CallbackResult]] = {}

    @property
    def port(self) -> int:
        return self._port

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self._port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        for future in self._pending.values():
            if not future.done():
                future.cancel()
        self._pending.clear()

    def callback_urls(self, token: str) -> tuple[str, str, str]:
        """Return (success_url, error_url, cancel_url) for the given token."""
        base = f"http://127.0.0.1:{self._port}/callback/{token}"
        return (
            f"{base}?status=success",
            f"{base}?status=error",
            f"{base}?status=cancel",
        )

    def register(self, token: str) -> "asyncio.Future[CallbackResult]":
        """Create and store a Future that resolves when the callback fires."""
        future: asyncio.Future[CallbackResult] = asyncio.get_event_loop().create_future()
        self._pending[token] = future
        return future

    def cancel_pending(self, token: str) -> None:
        future = self._pending.pop(token, None)
        if future and not future.done():
            future.cancel()

    async def _handle(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            data = await asyncio.wait_for(reader.read(8192), timeout=5.0)
            lines = data.decode(errors="replace").split("\r\n")
            if not lines:
                return

            parts = lines[0].split(" ")
            if len(parts) < 2:
                return

            parsed = urlparse(parts[1])
            segments = parsed.path.strip("/").split("/")

            # Expect path: /callback/{token}
            if len(segments) == 2 and segments[0] == "callback":
                token = segments[1]
                qparams = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                status = qparams.pop("status", "unknown")

                future = self._pending.pop(token, None)
                if future and not future.done():
                    future.set_result(CallbackResult(status=status, params=qparams))

            writer.write(
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Length: 0\r\n"
                b"Connection: close\r\n"
                b"\r\n"
            )
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()
            await writer.wait_closed()
