"""Keyed hashing for client IPs we store (view dedup, shard logs)."""

import hashlib
import hmac

from django.conf import settings


def hash_ip(ip: str) -> str:
    """A 32-hex-char HMAC-SHA256 of the IP. Without IP_HASH_SECRET it can't be brute-forced back."""
    if not ip:
        return ""
    key = settings.IP_HASH_SECRET.encode()
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()[:32]
