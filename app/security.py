"""Băm mật khẩu website và mã hóa mật khẩu tài khoản Hải quan (mục 9)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

# --- Mật khẩu đăng nhập website (scrypt) -----------------------------------
_N, _R, _P = 2**14, 8, 1


def bam_mat_khau(mat_khau: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(mat_khau.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(h).decode()}"


def kiem_mat_khau(mat_khau: str, da_bam: str) -> bool:
    try:
        _, salt_b64, h_b64 = da_bam.split("$")
    except ValueError:
        return False
    h = hashlib.scrypt(mat_khau.encode(), salt=base64.b64decode(salt_b64), n=_N, r=_R, p=_P)
    return hmac.compare_digest(h, base64.b64decode(h_b64))


# --- Mật khẩu tài khoản Hải quan (AES-256-GCM, khóa nằm ngoài CSDL) --------
def _khoa(path: Path | None = None) -> bytes:
    path = path or get_settings().secret_key_file
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64encode(AESGCM.generate_key(bit_length=256)))
        os.chmod(path, 0o600)
    return base64.b64decode(path.read_bytes().strip())


def ma_hoa(van_ban: str, path: Path | None = None) -> str:
    nonce = os.urandom(12)
    ct = AESGCM(_khoa(path)).encrypt(nonce, van_ban.encode(), b"ptxnc-hq")
    return base64.b64encode(nonce + ct).decode()


def giai_ma(ma: str, path: Path | None = None) -> str:
    raw = base64.b64decode(ma)
    return AESGCM(_khoa(path)).decrypt(raw[:12], raw[12:], b"ptxnc-hq").decode()
