"""Tests for the client setup-instruction snippets (pure, no Qt)."""
import json
import unittest

from procman.mcp_instructions import client_instructions, ENV_VAR

ENDPOINT = "http://127.0.0.1:8765/mcp"
TOKEN = "abc123token"


class ClientInstructionsTests(unittest.TestCase):
    def setUp(self):
        self.blocks = client_instructions(ENDPOINT, TOKEN)

    def test_covers_all_four_clients(self):
        keys = list(self.blocks)
        self.assertEqual(
            keys,
            ["Generic MCP client", "Claude Code", "GitHub Copilot", "OpenAI Codex"],
        )

    def test_every_block_has_code_and_note(self):
        for name, block in self.blocks.items():
            self.assertIn("code", block, name)
            self.assertIn("note", block, name)
            self.assertTrue(block["code"].strip(), name)
            self.assertTrue(block["note"].strip(), name)

    def test_generic_has_endpoint_and_token_and_is_valid_json(self):
        code = self.blocks["Generic MCP client"]["code"]
        self.assertIn(ENDPOINT, code)
        self.assertIn(TOKEN, code)
        parsed = json.loads(code)  # must be valid JSON
        self.assertIn("mcpServers", parsed)

    def test_claude_code_command(self):
        code = self.blocks["Claude Code"]["code"]
        self.assertIn("claude mcp add --transport http", code)
        self.assertIn(ENDPOINT, code)
        self.assertIn(f"Bearer {TOKEN}", code)

    def test_copilot_is_valid_json_with_servers_key(self):
        code = self.blocks["GitHub Copilot"]["code"]
        parsed = json.loads(code)
        self.assertIn("servers", parsed)               # VS Code uses "servers"
        self.assertNotIn("mcpServers", parsed)
        server = parsed["servers"]["qttaskmanager"]
        self.assertEqual(server["type"], "http")
        self.assertEqual(server["url"], ENDPOINT)
        self.assertEqual(server["headers"]["Authorization"], f"Bearer {TOKEN}")

    def test_codex_toml_uses_env_var_not_inline_token(self):
        code = self.blocks["OpenAI Codex"]["code"]
        self.assertIn("[mcp_servers.qttaskmanager]", code)
        self.assertIn(f'url = "{ENDPOINT}"', code)
        self.assertIn("bearer_token_env_var", code)
        self.assertIn(ENV_VAR, code)
        # Token is sourced from the env var, not embedded in the TOML.
        self.assertNotIn(TOKEN, code)
        # ...but the note tells the user which env var to set.
        self.assertIn(ENV_VAR, self.blocks["OpenAI Codex"]["note"])

    def test_token_substituted_not_placeholder(self):
        for name in ("Generic MCP client", "Claude Code", "GitHub Copilot"):
            self.assertNotIn("<TOKEN>", self.blocks[name]["code"], name)


if __name__ == "__main__":
    unittest.main()
