"""Security rules verifying localhost origin restrictions."""

from typing import Set

ALLOWED_LOCALHOST_IPS: Set[str] = {
    "127.0.0.1",
    "::1",
    "localhost",
    "0:0:0:0:0:0:0:1",
    "::ffff:127.0.0.1",
}


def is_localhost_ip(client_ip: str) -> bool:
    """Return True if the remote IP address originates from localhost loopback interface."""
    return client_ip in ALLOWED_LOCALHOST_IPS
