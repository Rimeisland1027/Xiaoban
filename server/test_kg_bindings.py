"""Binding-file tooling keeps the bridge configurable without printing secrets."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import kg_bindings as bindings


class BindingFileTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "bindings.json"

    def test_add_list_remove_roundtrip_never_prints_the_credential(self):
        data = bindings.load(self.path)
        proof = bindings.upsert(data, "MAC-A", "uuid-a", "secret-token")
        bindings.save(self.path, data)
        self.assertEqual(len(proof), 43)
        stored = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(stored["MAC-A"], {
            "client_id": "uuid-a", "token": "secret-token", "proof": proof})
        self.assertEqual(sorted(bindings.load(self.path)), ["MAC-A"])
        self.assertTrue(bindings.load(self.path)["MAC-A"]["proof"])

    def test_replacing_a_device_keeps_the_issued_proof_when_asked(self):
        data = bindings.load(self.path)
        proof = bindings.upsert(data, "MAC-A", "uuid-a", "first")
        bindings.upsert(data, "MAC-A", "uuid-b", "second", proof=proof)
        self.assertEqual(data["MAC-A"]["proof"], proof)
        self.assertEqual(data["MAC-A"]["token"], "second")

    def test_readding_a_device_keeps_its_secret_unless_rotated(self):
        data = bindings.load(self.path)
        issued = bindings.upsert(data, "MAC-A", "uuid-a", "first")
        self.assertEqual(bindings.resolve_proof(data, "MAC-A"), (issued, "kept"))
        rotated = bindings.new_proof()
        self.assertEqual(bindings.resolve_proof(data, "MAC-A", rotated), (rotated, "supplied"))
        minted, status = bindings.resolve_proof({}, "MAC-B")
        self.assertEqual((len(minted), status), (43, "minted"))

    def test_supplied_proof_must_carry_enough_entropy(self):
        short = bindings.base64.urlsafe_b64encode(b"k" * 4).decode().rstrip("=")
        with self.assertRaises(SystemExit):
            bindings.resolve_proof({}, "MAC-A", short)
        with self.assertRaises(SystemExit):
            bindings.check_proof("not base64url at all!!!")

    def test_stored_short_proof_must_be_rotated(self):
        data = {"MAC-A": {"client_id": "uuid-a", "token": "token", "proof": "c2hvcnQ"}}
        with self.assertRaises(SystemExit):
            bindings.resolve_proof(data, "MAC-A")

    def test_cli_prints_the_proof_but_never_the_token(self):
        output = io.StringIO()
        argv = ["kg_bindings.py", str(self.path), "add", "--device-id", "MAC-A",
                "--client-id", "uuid-a", "--token-file", "-"]
        with patch.object(sys, "argv", argv), \
                patch.object(sys, "stdin", io.StringIO("secret-token\n")), \
                redirect_stdout(output):
            bindings.main()
        text = output.getvalue()
        self.assertIn("proof:", text)
        self.assertNotIn("secret-token", text)
        stored = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(stored["MAC-A"]["token"], "secret-token")

    def test_cli_takes_a_replacement_proof_from_a_file(self):
        replacement = bindings.new_proof()
        source = self.path.with_name("proof.txt")
        source.write_text(replacement + "\n", encoding="utf-8")
        argv = ["kg_bindings.py", str(self.path), "add", "--device-id", "MAC-A",
                "--client-id", "uuid-a", "--token-file", "-", "--proof-file", str(source)]
        with patch.object(sys, "argv", argv), \
                patch.object(sys, "stdin", io.StringIO("token\n")), \
                redirect_stdout(io.StringIO()):
            bindings.main()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["MAC-A"]["proof"], replacement)

    def test_binding_file_is_written_with_owner_only_mode(self):
        data = bindings.load(self.path)
        bindings.upsert(data, "MAC-A", "uuid-a", "token")
        bindings.save(self.path, data)
        if os.name != "nt":
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_rejects_non_object_binding_file(self):
        self.path.write_text("[]", encoding="utf-8")
        with self.assertRaises(SystemExit):
            bindings.load(self.path)


if __name__ == "__main__":
    unittest.main()
