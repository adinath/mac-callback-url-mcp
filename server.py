"""MCP server exposing x-callback-url and Apple Shortcuts tools."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from mcp.server.fastmcp import FastMCP

from callback import CallbackServer
from shortcuts import run_shortcut as _run_shortcut

_callback_server = CallbackServer()


@asynccontextmanager
async def lifespan(app: FastMCP):
    await _callback_server.start()
    yield
    await _callback_server.stop()


mcp = FastMCP(
    "mac-callback-url-mcp",
    instructions=(
        "Tools for invoking Mac applications via the x-callback-url protocol "
        "and for running Apple Shortcuts."
    ),
    lifespan=lifespan,
)


@mcp.tool()
async def open_x_callback_url(
    url: str,
    timeout: float = 30.0,
    no_callback: bool = False,
) -> str:
    """Open a Mac app action via x-callback-url and optionally wait for the result.

    By default, injects x-success, x-error, and x-cancel callback parameters and
    blocks until the app calls back. Set no_callback=True for apps that reject HTTP
    callback URLs (e.g. Agenda) — the action still executes, but no result is returned.

    IMPORTANT: When the target app signals completion it opens the callback URL
    in your default browser, which briefly flashes a blank tab — this is normal.

    Args:
        url: The x-callback-url to invoke, e.g. "things:///add?title=Buy+milk"
        timeout: Seconds to wait for the callback before giving up (default 30)
        no_callback: If True, open the URL and return immediately without waiting
    """
    if no_callback:
        parsed = urlparse(url)
        params = parse_qs(parsed.query, keep_blank_values=True)
        params["x-source"] = ["mac-callback-url-mcp"]
        flat_params = {k: v[0] for k, v in params.items()}
        final_url = urlunparse(parsed._replace(query=urlencode(flat_params)))

        proc = await asyncio.create_subprocess_exec(
            "open", final_url,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            return f"Failed to open URL: {stderr.decode(errors='replace').strip()}"
        return "Opened (fire-and-forget — no callback waited for)."

    token = str(uuid.uuid4())
    success_url, error_url, cancel_url = _callback_server.callback_urls(token)

    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)
    params.update({
        "x-success": [success_url],
        "x-error": [error_url],
        "x-cancel": [cancel_url],
        "x-source": ["mac-callback-url-mcp"],
    })
    flat_params = {k: v[0] for k, v in params.items()}
    final_url = urlunparse(parsed._replace(query=urlencode(flat_params)))

    future = _callback_server.register(token)

    proc = await asyncio.create_subprocess_exec(
        "open", final_url,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        _callback_server.cancel_pending(token)
        return f"Failed to open URL: {stderr.decode(errors='replace').strip()}"

    try:
        result = await asyncio.wait_for(future, timeout=timeout)
    except asyncio.TimeoutError:
        _callback_server.cancel_pending(token)
        return (
            f"Timed out after {timeout}s waiting for callback. "
            "The action may still be running, or the app does not support x-callback-url callbacks."
        )

    if result.status == "success":
        if result.params:
            pairs = ", ".join(f"{k}={v}" for k, v in result.params.items())
            return f"Success. Returned: {pairs}"
        return "Success."
    elif result.status == "error":
        code = result.params.get("errorCode", "unknown")
        msg = result.params.get("errorMessage", "no message")
        return f"Error {code}: {msg}"
    else:
        return "Cancelled."


@mcp.tool()
async def run_shortcut(name: str, input: str = "", timeout: float = 60.0) -> str:
    """Run an Apple Shortcut by name and return its output.

    Args:
        name: Exact shortcut name as shown in the Shortcuts app (case-sensitive)
        input: Optional text to pass as input to the shortcut
        timeout: Seconds to wait before giving up (default 60)
    """
    try:
        output = await _run_shortcut(name, input, timeout)
        return output or f"Shortcut '{name}' ran successfully (no output)."
    except (TimeoutError, RuntimeError) as e:
        return str(e)
