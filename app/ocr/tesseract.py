"""Gọi Tesseract cài trên máy chủ (gói vie, khm, eng)."""
from __future__ import annotations

import shutil
import subprocess

import cv2
import numpy as np


def co_tesseract() -> bool:
    return shutil.which("tesseract") is not None


def doc_chu(img: np.ndarray, ngon_ngu: str = "vie", psm: int = 6, chi_ky_tu: str | None = None) -> str:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return ""
    cmd = ["tesseract", "stdin", "stdout", "-l", ngon_ngu, "--psm", str(psm)]
    if chi_ky_tu:
        cmd += ["-c", f"tessedit_char_whitelist={chi_ky_tu}"]
    try:
        r = subprocess.run(cmd, input=buf.tobytes(), capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.decode("utf-8", errors="replace")
