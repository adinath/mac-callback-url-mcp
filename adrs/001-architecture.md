# ADR 001: Overall Architecture

Date: 2026-05-08  
Status: Accepted

## Context

We need an MCP server that lets Claude (and other MCP clients) invoke Mac applications via x-callback-url and run Apple Shortcuts. The server runs locally on macOS.

## Decisions

### 1. Transport: stdio

**Decision:** Use MCP stdio transport.

**Reason:** Stdio is the standard transport for local MCP servers. Claude Desktop and Claude Code launch the process directly — no daemon, no port management, no auth surface.

### 2. Callback mechanism: local HTTP server

**Decision:** Spin up an `asyncio` HTTP server on a random port at startup. Inject `x-success`, `x-error`, and `x-cancel` URLs pointing to this server into every outgoing x-callback-url invocation.

**Alternatives considered:**
- **Custom URL scheme** (`mcp-callback://`): Would avoid a browser popup but requires a bundled macOS app (`.app` bundle) with an `Info.plist`. Not viable for a Python script.
- **Polling / fire-and-forget**: Simpler but lossy — no return values, no error detection.
- **AppleScript**: App-specific, not generic.

**Known limitation:** When the target app calls back, it opens the `http://127.0.0.1` URL via `NSWorkspace.openURL`, which routes through the default browser. This causes a brief blank tab to flash. It is cosmetically annoying but functionally correct.

### 3. Apple Shortcuts: `shortcuts` CLI

**Decision:** Use the macOS `shortcuts` CLI (`/usr/bin/shortcuts run <name>`) rather than AppleScript or URL schemes.

**Reason:** The `shortcuts` CLI supports stdin input and stdout output natively. No third-party dependencies, no sandboxing gymnastics.

### 4. Single generic tool, not per-app tools

**Decision:** One `open_x_callback_url` tool that accepts any URL rather than app-specific tools (`add_things_task`, `create_bear_note`, etc.).

**Reason:** Keeps the server lean. App-specific ergonomics belong at the prompt / system message layer, not in tool signatures. Per-app tools can be added on top as convenience wrappers if needed.

### 5. Flat file layout

**Decision:** No `src/` package — all modules at root (`server.py`, `callback.py`, `shortcuts.py`, `main.py`).

**Reason:** This is a single-concern local tool, not a library. A package hierarchy adds ceremony with no benefit at this scale.
