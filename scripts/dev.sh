#!/usr/bin/env bash
# Quick helpers for working on mac-callback-url-mcp locally.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

cmd="${1:-help}"

case "$cmd" in
  install)
    echo "Installing dependencies..."
    cd "$REPO_DIR"
    uv sync
    ;;

  run)
    echo "Starting MCP server (stdio — use an MCP client to interact)..."
    cd "$REPO_DIR"
    uv run python main.py
    ;;

  test-shortcut)
    # Usage: ./scripts/dev.sh test-shortcut "My Shortcut Name" "optional input"
    name="${2:?Usage: $0 test-shortcut <shortcut-name> [input]}"
    input="${3:-}"
    echo "Running shortcut: $name"
    shortcuts run "$name" <<< "$input"
    ;;

  inspect)
    echo "Inspecting MCP server tools via mcp dev..."
    cd "$REPO_DIR"
    uv run mcp dev main.py
    ;;

  claude-config)
    # Print the JSON snippet to add to Claude Desktop / Claude Code settings
    echo ""
    echo "Add this to your Claude Desktop mcpServers config (~/.config/claude/claude_desktop_config.json):"
    echo ""
    cat <<JSON
{
  "mcpServers": {
    "mac-callback-url": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "$REPO_DIR",
        "python",
        "main.py"
      ]
    }
  }
}
JSON
    echo ""
    echo "Or for Claude Code, add to .claude/mcp.json in your project."
    ;;

  help|*)
    echo "Usage: $0 <command>"
    echo ""
    echo "Commands:"
    echo "  install          Install Python dependencies via uv"
    echo "  run              Start the MCP server"
    echo "  inspect          Open mcp dev inspector UI"
    echo "  test-shortcut    Run a named shortcut from the terminal"
    echo "  claude-config    Print the MCP config snippet for Claude Desktop"
    ;;
esac
