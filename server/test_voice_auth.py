"""The bridge must not lend a device credential on OTA identity alone."""
import asyncio
import base64
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from test_paths import first_existing, source_file, voice_dir, voice_module

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = voice_module("knowledgeVoice.py")
CONTEXT = "xiaoban-kg-v1"


def load_bridge():
    spec = importlib.util.spec_from_file_location("knowledge_voice_auth_test", BRIDGE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sign(proof, device, client, issued):
    """Independent implementation of the documented wire format."""
    key = base64.urlsafe_b64decode(proof + "=" * (-len(proof) % 4))
    message = f"{CONTEXT}|{device}|{client}|{issued}".encode()
    return base64.urlsafe_b64encode(hmac.new(key, message, "sha256").digest()).decode().rstrip("=")


def proof_header(proof, device, client, issued=None):
    issued = int(time.time()) if issued is None else issued
    return f"v1.{issued}.{sign(proof, device, client, issued)}"


# Each accepted proof is remembered by the bridge, so give every test its own stamp.
_STAMPS = iter(range(1, 1000))


def stamp():
    return int(time.time()) - 200 - next(_STAMPS)


class VoiceAuthTests(unittest.TestCase):
    def setUp(self):
        self.voice = load_bridge()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.binding = Path(directory.name) / "bindings.json"
        self.token = "8096-device-token"
        self.proof = base64.urlsafe_b64encode(b"k" * 32).decode().rstrip("=")
        self.write_binding()
        self.flow = SimpleNamespace(
            re=re, TUTOR_WORDS=("开始复习",), WAKE_WORDS=("小伴",), CONFIRM_YES=("对",),
            NO_WORDS=("不",), _speak=AsyncMock(), _ask_confirm=AsyncMock(), _speak_review_start=AsyncMock())

    def write_binding(self, **entry):
        data = {"client_id": "uuid-a", "token": self.token, "proof": self.proof}
        data.update(entry)
        data = {key: value for key, value in data.items() if value is not None}
        self.binding.write_text(json.dumps({"MAC-A": data}), encoding="utf-8")

    def rewrite_binding(self, **entry):
        """Rewrite the file with a strictly newer mtime; Windows clock ticks are coarse."""
        self.write_binding(**entry)
        self._mtime = getattr(self, "_mtime", 1_700_000_000) + 10
        os.utime(self.binding, ns=(self._mtime * 10**9, self._mtime * 10**9))

    def connect(self, verified=True, device="MAC-A", client="uuid-a", proof=None,
                auth_enable=True):
        headers = {"device-id": device, "client-id": client, "authorization": "Bearer WS"}
        if proof is not None:
            headers["x-xiaoban-proof"] = proof
        auth = SimpleNamespace(verify_token=Mock(return_value=verified))
        server = SimpleNamespace(auth=auth, auth_enable=auth_enable)
        return SimpleNamespace(headers=headers, server=server)

    def test_ota_credential_alone_is_rejected(self):
        """A valid OTA-issued WebSocket token is not proof of the physical device."""
        conn = self.connect()
        self.assertTrue(conn.server.auth.verify_token("WS", "uuid-a", "MAC-A"))
        with patch.object(self.voice, "request") as call:
            self.assertIsNone(self.voice.device_token(conn, str(self.binding)))
            with patch.dict(os.environ, XIAOBAN_KG_BINDINGS=str(self.binding)):
                self.assertFalse(asyncio.run(self.voice.handle(conn, "开始复习", self.flow)))
        call.assert_not_called()

    def test_other_device_client_or_stale_proof_is_rejected(self):
        now = int(time.time())
        cases = [
            ("proof bound to another device",
             self.connect(proof=proof_header(self.proof, "MAC-B", "uuid-a"))),
            ("proof bound to another client",
             self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-b"))),
            ("connection claiming an unknown device",
             self.connect(device="MAC-B", proof=proof_header(self.proof, "MAC-B", "uuid-a"))),
            ("stale",
             self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", now - 3600))),
            ("future",
             self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", now + 3600))),
        ]
        for name, conn in cases:
            with self.subTest(name):
                self.assertIsNone(self.voice.device_token(conn, str(self.binding)))
        with self.subTest("tampered signature"):
            value = proof_header(self.proof, "MAC-A", "uuid-a")
            self.assertIsNone(self.voice.device_token(
                self.connect(proof=value[:-2] + ("AA" if value[-2:] != "AA" else "BB")),
                str(self.binding)))
        with self.subTest("malformed"):
            self.assertIsNone(self.voice.device_token(
                self.connect(proof="v1.notanumber.sig"), str(self.binding)))
        with self.subTest("non-ascii signature"):
            self.assertIsNone(self.voice.device_token(
                self.connect(proof=f"v1.{now}." + "é" * 43), str(self.binding)))

    def test_binding_without_operator_proof_fails_closed(self):
        self.write_binding(proof=None)
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a"))
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))

    def test_valid_independent_proof_unlocks_the_bridge(self):
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        calls = []

        def service(token, route, data=None):
            calls.append((token, route))
            self.assertEqual(token, self.token)
            if route == "/session":
                return {"session": None}
            if route == "/selection":
                return {"selection_id": "s1", "student_id": "st", "lesson_id": "L", "period_no": 1}
            raise AssertionError(route)

        with patch.object(self.voice, "request", side_effect=service):
            with patch.dict(os.environ, XIAOBAN_KG_BINDINGS=str(self.binding)):
                self.assertTrue(asyncio.run(self.voice.handle(conn, "开始复习", self.flow)))
        self.assertEqual([route for _, route in calls], ["/session", "/selection"])
        self.assertTrue(conn.kg_active)
        # The proof is checked once per connection; later turns reuse the binding.
        conn.headers.pop("x-xiaoban-proof")
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)
        # A new connection without the proof is still refused.
        self.assertIsNone(self.voice.device_token(self.connect(), str(self.binding)))

    def test_failed_websocket_signature_still_rejects(self):
        conn = self.connect(verified=False, proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))

    def test_operator_proof_is_the_gate_when_websocket_auth_is_disabled(self):
        """The shipped config has auth.enabled=false, so OTA issues no token at all."""
        issued = stamp()
        bare = self.connect(auth_enable=False)
        bare.headers.pop("authorization")
        self.assertIsNone(self.voice.device_token(bare, str(self.binding)))
        conn = self.connect(auth_enable=False, proof=proof_header(self.proof, "MAC-A", "uuid-a", issued))
        conn.headers.pop("authorization")
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)

    def test_a_proof_is_single_use_across_connections(self):
        header = proof_header(self.proof, "MAC-A", "uuid-a", stamp())
        first = self.connect(proof=header)
        self.assertEqual(self.voice.device_token(first, str(self.binding)), self.token)
        replay = self.connect(proof=header)
        self.assertIsNone(self.voice.device_token(replay, str(self.binding)))

    def test_token_rotation_reaches_the_same_connection_while_the_proof_is_fresh(self):
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)
        self.rewrite_binding(token="rotated-token")
        # Token rotation is not a revocation: the fresh proof lets the entry be re-read.
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), "rotated-token")

    def test_removing_the_proof_revokes_the_connection(self):
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)
        self.rewrite_binding(proof=None)
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))

    def test_editing_another_device_keeps_this_connection_working(self):
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)
        self.binding.write_text(json.dumps({
            "MAC-A": {"client_id": "uuid-a", "token": self.token, "proof": self.proof},
            "MAC-B": {"client_id": "uuid-b", "token": "other", "proof": self.proof}}),
            encoding="utf-8")
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)

    def test_proof_spend_cache_refuses_new_proofs_when_full(self):
        limit = self.voice.PROOF_CACHE_LIMIT
        self.voice._USED_PROOFS.update({f"sig{i}": time.time() + 1000 for i in range(limit)})
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))

    def test_rotating_the_proof_invalidates_the_old_secret(self):
        old = proof_header(self.proof, "MAC-A", "uuid-a", stamp())
        self.assertEqual(self.voice.device_token(self.connect(proof=old), str(self.binding)), self.token)
        fresh = base64.urlsafe_b64encode(b"n" * 32).decode().rstrip("=")
        self.rewrite_binding(proof=fresh)
        self.assertIsNone(self.voice.device_token(self.connect(proof=old), str(self.binding)))
        self.assertEqual(
            self.voice.device_token(self.connect(proof=proof_header(fresh, "MAC-A", "uuid-a", stamp())),
                                    str(self.binding)),
            self.token)

    def test_proof_secret_boundary(self):
        boundary = base64.urlsafe_b64encode(b"k" * 16).decode().rstrip("=")
        self.rewrite_binding(proof=boundary)
        conn = self.connect(proof=proof_header(boundary, "MAC-A", "uuid-a", stamp()))
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)

    def test_short_proof_secret_is_rejected(self):
        short = base64.urlsafe_b64encode(b"k" * 8).decode().rstrip("=")
        self.write_binding(proof=short)
        conn = self.connect(proof=proof_header(short, "MAC-A", "uuid-a", stamp()))
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))

    def test_header_names_are_matched_case_insensitively(self):
        issued = stamp()
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", issued))
        conn.headers = {"Device-Id": "MAC-A", "Client-Id": "uuid-a",
                        "Authorization": "Bearer WS", "X-Xiaoban-Proof": conn.headers["x-xiaoban-proof"]}
        self.assertEqual(self.voice.device_token(conn, str(self.binding)), self.token)

    def test_missing_binding_file_fails_closed(self):
        conn = self.connect(proof=proof_header(self.proof, "MAC-A", "uuid-a", stamp()))
        self.binding.unlink()
        self.assertIsNone(self.voice.device_token(conn, str(self.binding)))


if __name__ == "__main__":
    unittest.main()
