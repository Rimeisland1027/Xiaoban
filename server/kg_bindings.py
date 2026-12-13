"""Operator tooling for the Xiaozhi voice bridge binding file.

The voice bridge borrows a long-lived 8096 device credential for a Xiaozhi
connection. The OTA-issued WebSocket signature cannot prove which physical
device is connected, so every entry also carries an operator-issued proof
secret. The device keeps that secret; the bridge only lends the credential to a
connection that signs the current device-id/client-id with it.

Usage (run from the desktop project, banxue virtualenv):

    python -B server/kg_bindings.py "%LOCALAPPDATA%\\xiaoban\\bindings.json" add \
        --device-id 3C:71:BF:00:00:01 --client-id <client-uuid> --token-file -

``--token-file -`` reads the 8096 device token from stdin so it never lands in
shell history. A replacement proof is only accepted through ``--proof-file``
(file or ``-`` for stdin) so it never appears in argv. The generated proof is
printed once; write it into the device NVS as ``kg_proof`` (namespace ``xiaoban``).

Keep the file out of the repository, ``handoff/`` and backups: it holds both the
long-lived 8096 token and the proof secret.
"""
import argparse
import base64
import getpass
import json
import os
from pathlib import Path
import secrets
import sys


def new_proof():
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("utf-8").rstrip("=")


PROOF_MIN_BYTES = 16


def check_proof(secret):
    """Reject secrets too short to survive the bridge's online guessing bound."""
    try:
        size = len(base64.urlsafe_b64decode(secret + "=" * (-len(secret) % 4)))
    except (TypeError, ValueError):
        size = 0
    if size < PROOF_MIN_BYTES:
        raise SystemExit(f"proof must be base64url for at least {PROOF_MIN_BYTES} bytes")
    return secret


def resolve_proof(bindings, device_id, proof=None):
    """Re-adding a device keeps its issued secret unless a new one is supplied.

    Returns (proof, status) where status is ``minted``, ``kept`` or ``supplied``.
    Rotating the proof therefore requires an explicit value, so re-running
    ``add`` to refresh the 8096 token cannot silently break a provisioned device.
    """
    if proof:
        return check_proof(proof), "supplied"
    existing = bindings.get(device_id)
    if isinstance(existing, dict) and isinstance(existing.get("proof"), str) and existing["proof"]:
        try:
            return check_proof(existing["proof"]), "kept"
        except SystemExit:
            raise SystemExit("the stored proof for this device is too short; "
                             "replace it with --proof-file") from None
    return new_proof(), "minted"


def upsert(bindings, device_id, client_id, token, proof=None):
    """Add or replace one device entry; returns the proof secret for this device."""
    proof = check_proof(proof) if proof else new_proof()
    bindings[device_id] = {"client_id": client_id, "token": token, "proof": proof}
    return proof


def load(path):
    path = Path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("binding file must be a JSON object keyed by device-id")
    return data


def save(path, bindings):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(bindings, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    os.replace(temp, path)


def read_file_arg(path):
    try:
        if str(path) == "-":
            return sys.stdin.readline().strip()
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise SystemExit(f"cannot read {path}: {exc}") from None


def read_token(path):
    if path is None:
        return getpass.getpass("8096 device token: ").strip()
    return read_file_arg(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bindings", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add")
    add.add_argument("--device-id", required=True)
    add.add_argument("--client-id", required=True)
    add.add_argument("--token-file", type=Path)
    add.add_argument("--proof-file", type=Path,
                     help="read the replacement secret from a file or stdin, never from argv")

    commands.add_parser("list")
    remove = commands.add_parser("remove")
    remove.add_argument("device_id")

    args = parser.parse_args()
    bindings = load(args.bindings)
    if args.command == "add":
        token = read_token(args.token_file)
        if not token:
            raise SystemExit("a non-empty 8096 device token is required")
        supplied = read_file_arg(args.proof_file) if args.proof_file is not None else None
        proof, status = resolve_proof(bindings, args.device_id, supplied)
        upsert(bindings, args.device_id, args.client_id, token, proof)
        save(args.bindings, bindings)
        print(f"device-id: {args.device_id}")
        print(f"client-id: {args.client_id}")
        if status == "kept":
            print("proof: unchanged (the existing device secret is kept)")
        elif status == "supplied":
            print("proof: replaced with the value you supplied (not echoed here)")
        else:
            print(f"proof: {proof}")
            print("Write that proof into the device NVS as kg_proof (namespace: xiaoban).")
    elif args.command == "list":
        for device_id, entry in bindings.items():
            entry = entry if isinstance(entry, dict) else {}
            marks = " ".join(name for name in ("token", "proof") if entry.get(name))
            print(f"{device_id}\t{entry.get('client_id', '-')}\t{marks or '-'}")
    else:
        if bindings.pop(args.device_id, None) is None:
            raise SystemExit("device-id not present in the binding file")
        save(args.bindings, bindings)
        print(f"removed {args.device_id}")


if __name__ == "__main__":
    main()
