# SPDX-License-Identifier: GPL-3.0-or-later
"""Two Blender windows: the second one moves its MCP server to the next free port."""
import socket

from helpers import SceneTest
from home_planner import mcpport


class McpPortTest(SceneTest):
    def test_answers_and_free_port(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((mcpport.HOST, 0))
        s.listen(1)
        port = s.getsockname()[1]
        try:
            self.assertTrue(mcpport.answers(port))
        finally:
            s.close()
        self.assertFalse(mcpport.answers(port))
        taken = {9878, 9879}
        self.assertEqual(mcpport.free_port(9877, lambda p: p in taken), 9880)
        self.assertIsNone(mcpport.free_port(9877, lambda p: True))

    def test_label_and_connection(self):
        old = dict(mcpport.state)
        try:
            mcpport.state.update(port=9878, moved_from=9877, error="")
            self.assertIn("second window", mcpport.label())
            r = self.hp.connection()
            self.assertEqual((r["mcp_port"], r["moved_from_port"]), (9878, 9877))
            self.assertEqual(r["name"], "(not saved)")
            self.assertRegex(r["home_planner"], r"^\d+\.\d+\.\d+$")
        finally:
            mcpport.state.update(old)
