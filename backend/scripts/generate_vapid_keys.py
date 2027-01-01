"""Prints a new VAPID key pair for browser push, ready for .env. Keep the private key secret."""

import base64
import sys

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


vapid = Vapid()
vapid.generate_keys()
public = vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
private = vapid.private_key.private_numbers().private_value.to_bytes(32, "big")
sys.stdout.write(f"VAPID_PUBLIC_KEY={_encode(public)}\nVAPID_PRIVATE_KEY={_encode(private)}\n")
