import contextlib
import hashlib
import hmac
import io
import json
import unittest
from unittest.mock import patch

from tools import xiaoban_console as menu


class LocalCheck(unittest.TestCase):
    def test_gateway_requires_real_courses_and_parent_page(self):
        with patch.object(menu, "get", side_effect=[
            '{"ok": true, "lessons": []}', '{"ok": true, "lessons": [1]}',
            "<title>page</title>", "bad json",
        ]):
            self.assertFalse(menu.probe(menu.check_gateway))
            self.assertTrue(menu.probe(menu.check_gateway))
            self.assertFalse(menu.probe(menu.check_gateway))

    def test_unavailable_services_are_reported_without_launching(self):
        output = io.StringIO()
        with patch.object(menu, "get", side_effect=ConnectionError), \
                patch.object(menu, "ROOT") as root, patch.object(menu.subprocess, "run") as run, \
                contextlib.redirect_stdout(output):
            (root / "a").read_text.return_value = "{}"
            self.assertEqual(menu.control("check"), 1)
            run.assert_not_called()
        self.assertEqual(output.getvalue().count("[异常]"), len(menu.CHECKS))

    def test_discovery_checks_signature_and_fresh_nonce(self):
        with patch.object(menu, "ROOT") as root, patch.object(menu.socket, "socket") as udp:
            (root / "file").read_text.return_value = json.dumps({"02:00:00:00:00:01": {"proof": "test"}})
            sock = udp.return_value.__enter__.return_value

            def respond(_):
                prefix = sock.send.call_args.args[0] + b" 127.0.0.1"
                return prefix + b" " + hmac.new(b"test", prefix, hashlib.sha256).hexdigest().encode()

            sock.recv.side_effect = respond
            self.assertTrue(menu.check_discovery())
            sock.recv.side_effect = None
            sock.recv.return_value = respond(512)
            self.assertFalse(menu.check_discovery())
            sock.connect.assert_called_with(("127.0.0.1", 38088))

    def test_failed_start_never_returns_success(self):
        with patch.object(menu.subprocess, "run") as run, patch.object(menu, "diagnose", return_value=0):
            run.return_value.returncode = 1
            self.assertNotEqual(menu.control("start"), 0)
