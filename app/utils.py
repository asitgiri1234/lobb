"""Small, dependency-free helpers."""

import secrets
import string

# Base62: digits + upper + lower. No punctuation, so a code is safe to drop
# into a URL path without escaping.
SHORT_CODE_ALPHABET: str = string.ascii_letters + string.digits


def generate_short_code(length: int) -> str:
    """Return a random base62 short code of ``length`` characters.

    ``secrets.choice`` is used rather than ``random.choice`` because it draws
    from the OS cryptographic RNG, so codes cannot be predicted from earlier
    ones — with ``random`` an attacker could enumerate other people's links.
    """
    if length <= 0:
        raise ValueError("Short code length must be a positive integer.")

    return "".join(secrets.choice(SHORT_CODE_ALPHABET) for _ in range(length))
