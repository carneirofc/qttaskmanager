"""Setup-instruction snippets for connecting MCP clients to this server.

Pure string building — no Qt — so it is easy to test and reuse. Each snippet
interpolates the *live* endpoint URL and bearer token so the user can copy a
ready-to-use configuration. Config formats verified against current client docs
(July 2026): Claude Code, VS Code / GitHub Copilot, and OpenAI Codex.
"""
from __future__ import annotations

import json

SERVER_NAME = "qttaskmanager"
# Codex sources the bearer token from an environment variable rather than
# embedding it in config.toml.
ENV_VAR = "QTM_MCP_TOKEN"


def client_instructions(endpoint: str, token: str) -> dict[str, dict[str, str]]:
    """Return {client_label: {"code", "note", "lang"}} for each supported client."""
    bearer = f"Bearer {token}"

    generic = json.dumps({
        "mcpServers": {
            SERVER_NAME: {
                "type": "streamable-http",
                "url": endpoint,
                "headers": {"Authorization": bearer},
            }
        }
    }, indent=2)

    claude = (
        f'claude mcp add --transport http {SERVER_NAME} {endpoint} '
        f'--header "Authorization: {bearer}"'
    )

    copilot = json.dumps({
        "servers": {
            SERVER_NAME: {
                "type": "http",
                "url": endpoint,
                "headers": {"Authorization": bearer},
            }
        }
    }, indent=2)

    codex = (
        f"[mcp_servers.{SERVER_NAME}]\n"
        f'url = "{endpoint}"\n'
        f'bearer_token_env_var = "{ENV_VAR}"\n'
    )

    return {
        "Generic MCP client": {
            "lang": "json",
            "code": generic,
            "note": ("Transport: Streamable HTTP. Point your client at the URL "
                     "above and send the Authorization header on every request. "
                     "Many clients accept this mcpServers block directly."),
        },
        "Claude Code": {
            "lang": "bash",
            "code": claude,
            "note": ("Run this in a terminal, then type /mcp inside Claude Code "
                     "to confirm the 'qttaskmanager' server is connected."),
        },
        "GitHub Copilot": {
            "lang": "json",
            "code": copilot,
            "note": ("Save as .vscode/mcp.json in your workspace (VS Code uses "
                     "the \"servers\" key, not \"mcpServers\"), then press Start "
                     "on the server in the MCP view or Copilot Chat."),
        },
        "OpenAI Codex": {
            "lang": "toml",
            "code": codex,
            "note": (f"Add to ~/.codex/config.toml, then set the {ENV_VAR} "
                     f"environment variable to the token above before launching "
                     f"Codex (Codex reads the bearer token from that variable)."),
        },
    }
