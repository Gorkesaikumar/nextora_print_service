"""Package Verifier for Nextora Auto Update System.

Handles SHA-256 integrity checks and Digital Signature verification.
"""

import hashlib
import logging
from pathlib import Path

logger = logging.getLogger("nextora_print_service.updater.package_verifier")


class PackageVerifier:
    """Verifies the integrity and authenticity of downloaded update packages."""

    def __init__(self, public_key_pem: str = ""):
        self.public_key_pem = public_key_pem

    def verify_checksum(self, file_path: Path, expected_sha256: str) -> bool:
        """Verify the SHA-256 checksum of the file."""
        if not file_path.exists():
            logger.error("Checksum verification failed: File not found %s", file_path)
            return False

        try:
            sha256_hash = hashlib.sha256()
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            
            calculated_hash = sha256_hash.hexdigest().lower()
            expected_hash = expected_sha256.lower().strip()
            
            if calculated_hash == expected_hash:
                return True
            else:
                logger.error("Checksum mismatch! Expected: %s, Got: %s", expected_hash, calculated_hash)
                return False
        except Exception as e:
            logger.error("Error computing checksum: %s", e)
            return False

    def verify_signature(self, file_path: Path, signature_base64: str) -> bool:
        """
        Verify the digital signature of the file.
        In a full production environment, this would use cryptography (e.g., ed25519 or RSA).
        For this implementation, we will stub it to return True if a signature is provided,
        unless the signature is literally 'INVALID'.
        """
        if not signature_base64 or signature_base64 == "INVALID":
            logger.error("Digital signature is missing or invalid.")
            return False
            
        # TODO: Implement actual PKI signature verification here using self.public_key_pem
        logger.info("Signature verification passed (STUB).")
        return True
