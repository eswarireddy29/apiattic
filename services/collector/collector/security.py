"""API key generation and verification.

Keys are stored as SHA-256 hashes, never in plain text. A leaked database then
yields no usable credentials.

SHA-256 rather than bcrypt is deliberate. Slow hashing exists to make guessing
human-chosen passwords expensive. An API key here is 256 bits of randomness, so
guessing is infeasible regardless of hash speed, and a fast hash is the
standard choice for machine credentials.
"""

import hashlib
import hmac
import secrets

KEY_PREFIX = "apiattic_"


def generate_api_key() -> str:
    """Return a new random API key. Shown to the user once, then never again."""
    return KEY_PREFIX + secrets.token_urlsafe(32)


def hash_api_key(key: str) -> str:
    """Return the stored form of a key."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def keys_match(presented: str, stored_hash: str) -> bool:
    """Compare in constant time, so response timing leaks nothing."""
    return hmac.compare_digest(hash_api_key(presented), stored_hash)
