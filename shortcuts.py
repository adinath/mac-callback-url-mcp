"""Apple Shortcuts runner via the `shortcuts` CLI."""

import asyncio


async def run_shortcut(
    name: str,
    input_text: str = "",
    timeout: float = 60.0,
) -> str:
    """Run a named Apple Shortcut and return its text output."""
    stdin_data = input_text.encode() if input_text else None

    proc = await asyncio.create_subprocess_exec(
        "shortcuts", "run", name,
        stdin=asyncio.subprocess.PIPE if stdin_data else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(stdin_data),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise TimeoutError(f"Shortcut '{name}' timed out after {timeout}s")

    if proc.returncode != 0:
        err = stderr.decode(errors="replace").strip()
        raise RuntimeError(f"Shortcut '{name}' failed (exit {proc.returncode}): {err}")

    return stdout.decode(errors="replace").strip()
