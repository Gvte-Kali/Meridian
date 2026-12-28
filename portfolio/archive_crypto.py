"""Authenticated encryption shared by Meridian portable archives."""
import secrets
from hashlib import scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

MAX_ARCHIVE = 128 * 1024 * 1024


def _cipher(password, header):
    if not isinstance(password, str) or not 16 <= len(password) <= 1024:
        raise ValueError("Phrase de sauvegarde : 16 à 1024 caractères.")
    return AESGCM(scrypt(password.encode(), salt=header[4:20],
                         n=32768, r=8, p=1, dklen=32, maxmem=67108864))


def encrypt(payload, password, magic=b"MER1"):
    if magic not in (b"MER1", b"MER2") or len(payload) > MAX_ARCHIVE - 48:
        raise ValueError("Archive trop volumineuse ou format inconnu.")
    header = magic + secrets.token_bytes(28)
    return header + _cipher(password, header).encrypt(header[20:], payload, header)


def decrypt(data, password, magic=b"MER1"):
    if not 48 <= len(data) <= MAX_ARCHIVE or data[:4] != magic:
        raise ValueError("Format de sauvegarde inconnu ou taille invalide.")
    header = data[:32]
    try:
        return _cipher(password, header).decrypt(header[20:], data[32:], header)
    except InvalidTag as exc:
        raise ValueError("Phrase incorrecte ou sauvegarde altérée.") from exc
