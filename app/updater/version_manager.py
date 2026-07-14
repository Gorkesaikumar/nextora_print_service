"""Version Manager for Nextora Auto Update System.

Implements Semantic Versioning comparison.
"""

import re
from typing import Tuple


class VersionManager:
    """Manages application versions and semantic comparison."""

    def __init__(self, current_version: str):
        self._current_version = self._normalize(current_version)

    @property
    def current_version(self) -> str:
        return self._current_version

    @staticmethod
    def _normalize(version_str: str) -> str:
        """Strip v prefix and spaces."""
        return version_str.strip().lstrip("vV")

    @staticmethod
    def _parse_semver(version_str: str) -> Tuple[int, int, int]:
        """Parse semver string into a tuple of integers."""
        v = VersionManager._normalize(version_str)
        parts = []
        for p in v.split("."):
            try:
                parts.append(int(p))
            except ValueError:
                parts.append(0)
        
        while len(parts) < 3:
            parts.append(0)
            
        return (parts[0], parts[1], parts[2])

    def is_update_available(self, remote_version: str) -> bool:
        """Return True if remote_version is strictly strictly greater than current_version."""
        remote = self._parse_semver(remote_version)
        current = self._parse_semver(self._current_version)
        return remote > current
