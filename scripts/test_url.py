"""Quick smoke test for open_x_callback_url — run with: uv run python scripts/test_url.py <url> [--no-callback]"""

import asyncio
import sys
import uuid
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

sys.path.insert(0, ".")
from callback import CallbackServer


async def test(url: str, timeout: float = 30.0, no_callback: bool = False) -> None:
    server = CallbackServer()
    await server.start()
    print(f"Callback server listening on port {server.port}")

    parsed = urlparse(url)
    params = parse_qs(parsed.query, keep_blank_values=True)
    params["x-source"] = ["mac-callback-url-mcp"]

    if no_callback:
        flat_params = {k: v[0] for k, v in params.items()}
        final_url = urlunparse(parsed._replace(query=urlencode(flat_params)))
        print(f"\nOpening (fire-and-forget): {final_url}\n")
        proc = await asyncio.create_subprocess_exec("open", final_url, stderr=asyncio.subprocess.PIPE)
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            print(f"ERROR: open failed: {stderr.decode().strip()}")
        else:
            print("Opened successfully.")
        await server.stop()
        return

    token = str(uuid.uuid4())
    success_url, error_url, cancel_url = server.callback_urls(token)
    params.update({
        "x-success": [success_url],
        "x-error": [error_url],
        "x-cancel": [cancel_url],
    })
    flat_params = {k: v[0] for k, v in params.items()}
    final_url = urlunparse(parsed._replace(query=urlencode(flat_params)))

    print(f"\nOpening: {final_url}\n")
    future = server.register(token)

    proc = await asyncio.create_subprocess_exec("open", final_url, stderr=asyncio.subprocess.PIPE)
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        print(f"ERROR: open failed: {stderr.decode().strip()}")
        await server.stop()
        return

    print(f"URL opened. Waiting up to {timeout}s for callback...")
    try:
        result = await asyncio.wait_for(future, timeout=timeout)
        print(f"\nCallback received!")
        print(f"  status : {result.status}")
        print(f"  params : {result.params}")
    except asyncio.TimeoutError:
        print(f"\nTimed out after {timeout}s — no callback received.")
        print("App may not support HTTP callback URLs. Try --no-callback.")

    await server.stop()


if __name__ == "__main__":
    args = sys.argv[1:]
    no_callback = "--no-callback" in args
    args = [a for a in args if a != "--no-callback"]
    url = args[0] if args else "agenda://x-callback-url/create-category?title=Agent%20Category"
    asyncio.run(test(url, no_callback=no_callback))
