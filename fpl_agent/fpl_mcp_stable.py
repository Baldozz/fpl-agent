"""Run fpl_mcp with a credential key that survives restarts and network changes.

fpl_mcp encrypts ~/.fpl-mcp/credentials.enc with a key derived from
``uuid.getnode()`` + user + home + ``platform.node()``. On this Mac both
``uuid.getnode()`` (a locally-administered MAC on Apple's internal ``anpi1``
interface) and the network-assigned hostname change on their own, so the store
kept becoming undecryptable and the FPL login had to be redone.

``patch()`` swaps the key material for the hardware UUID (IOPlatformUUID, fixed
for the life of the machine) + user + home. Every process that touches the
store must apply it — the MCP server (``.mcp.json``), the config CLI and
``live.py`` — or they will each read a different key.

Usage:
    python3 scripts/fpl_mcp_stable.py          # MCP server (what .mcp.json runs)
    python3 scripts/fpl_mcp_stable.py setup    # save a fresh FPL refresh token
    python3 scripts/fpl_mcp_stable.py test     # check the saved login works
"""
from __future__ import annotations

import base64
import getpass
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def hardware_uuid() -> str:
    """The Mac's IOPlatformUUID. Raises rather than falling back: a fallback
    would silently derive a different key and lose the store again."""
    out = subprocess.run(
        ["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
        capture_output=True, text=True, check=True, timeout=10).stdout
    m = re.search(r'"IOPlatformUUID"\s*=\s*"([0-9A-Fa-f-]{36})"', out)
    if not m:
        raise RuntimeError("IOPlatformUUID not found in ioreg output")
    return m.group(1)


def _stable_generate_key(self, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    material = (hardware_uuid() + getpass.getuser() + str(Path.home())).encode()
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=600000)
    return base64.urlsafe_b64encode(kdf.derive(material))


def patch() -> None:
    """Make fpl_mcp's CredentialManager use the stable key. Idempotent."""
    from fpl_mcp.fpl.credential_manager import CredentialManager
    CredentialManager._generate_key = _stable_generate_key


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    patch()
    if argv and argv[0] in ("setup", "test"):
        from fpl_mcp import cli
        sys.argv = ["fpl-mcp-config", *argv]
        cli.main()
    else:
        from fpl_mcp.__main__ import main as server_main
        server_main()


if __name__ == "__main__":
    main()
