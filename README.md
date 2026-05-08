# mac-callback-url-mcp

Local MCP server that gives Claude (and other MCP clients) two tools:

| Tool | What it does |
|------|-------------|
| `open_x_callback_url` | Invoke any Mac app action via x-callback-url and wait for the result |
| `run_shortcut` | Run a named Apple Shortcut and capture its output |

## Requirements

- macOS (obviously)
- Python 3.13+
- [uv](https://docs.astral.sh/uv/)

## Installation

```bash
git clone <repo>
cd mac-callback-url-mcp
./scripts/dev.sh install
```

## Connecting to Claude

Run `./scripts/dev.sh claude-config` to get the JSON snippet, then add it to your MCP configuration.

**Claude Desktop** — `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "mac-callback-url": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/mac-callback-url-mcp", "python", "main.py"]
    }
  }
}
```

**Claude Code** — `.claude/mcp.json` in any project:

```json
{
  "mcpServers": {
    "mac-callback-url": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/mac-callback-url-mcp", "python", "main.py"]
    }
  }
}
```

## Tools

### `open_x_callback_url`

```
url         : The x-callback-url to invoke
timeout     : Seconds to wait for callback (default 30)
no_callback : If True, open the URL and return immediately without waiting (default False)
```

By default the server injects `x-success`, `x-error`, and `x-cancel` callback parameters and blocks until the app calls back or the timeout expires.

Use `no_callback=True` for apps that reject HTTP callback URLs (e.g. Agenda returns a 401). The action still executes — you just don't get a result back.

**Examples:**

```
things:///add?title=Buy+milk&notes=whole+milk
bear://x-callback-url/create?title=Meeting+notes&text=...
omnifocus:///add?name=Review+PR
agenda://x-callback-url/create-category?title=My+Category   ← use no_callback=True
```

**Known limitation:** When the target app signals completion it opens the callback URL in your default browser, causing a brief blank tab. This is a macOS constraint — registering a custom URL scheme requires a bundled `.app`. See [ADR 001](adrs/001-architecture.md) for the full reasoning.

### `run_shortcut`

```
name    : Exact shortcut name as shown in the Shortcuts app
input   : Optional text input (default "")
timeout : Seconds to wait (default 60)
```

Uses the macOS `shortcuts` CLI. The shortcut's return value (if any) is captured and returned as text.

**Example prompt:**

> Run my "Daily Summary" shortcut and show me the output.

## Development

```bash
# Start the MCP dev inspector (browser UI)
./scripts/dev.sh inspect

# Run a shortcut directly from the terminal to verify it works
./scripts/dev.sh test-shortcut "My Shortcut" "optional input text"
```

## How x-callback-url works

The [x-callback-url](https://x-callback-url.com) spec is a URL scheme convention:

```
appname://x-callback-url/action?param=value&x-source=caller&x-success=successURL
```

When the action completes, the app opens `successURL`. This server intercepts those callbacks via a local HTTP server on a random port. The app → browser → HTTP server chain is all on localhost.

Apps with known x-callback-url support: Things 3, Bear, OmniFocus, Fantastical, Drafts, 1Password, Airmail, and many others.
