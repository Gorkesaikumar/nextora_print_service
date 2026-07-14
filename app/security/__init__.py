"""Security module exporting localhost verification rules."""

from app.security.localhost import ALLOWED_LOCALHOST_IPS, is_localhost_ip

__all__ = ["ALLOWED_LOCALHOST_IPS", "is_localhost_ip"]
