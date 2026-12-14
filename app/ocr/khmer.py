"""Chuyển địa chỉ chữ Khmer sang chữ Latin bằng danh mục địa danh, chạy trên máy chủ (mục 6.1).

Danh mục mặc định chỉ có 25 tỉnh/thành. Nạp thêm huyện, xã, làng từ một nguồn công khai có cả tên Khmer
và tên Latin (ví dụ bảng mã hành chính của Campuchia) vào tệp CSV `DIA_DANH_CSV` với cột `khmer,latin,cap`.
Phần không khớp được tô vàng để người dùng sửa; bản dịch máy offline (NLLB) là bước làm sau.
"""
from __future__ import annotations

import csv
import difflib
import os
import re
from functools import lru_cache
from pathlib import Path

TINH = {
    "បន្ទាយមានជ័យ": "BANTEAY MEANCHEY", "បាត់ដំបង": "BATTAMBANG", "កំពង់ចាម": "KAMPONG CHAM",
    "កំពង់ឆ្នាំង": "KAMPONG CHHNANG", "កំពង់ស្ពឺ": "KAMPONG SPEU", "កំពង់ធំ": "KAMPONG THOM",
    "កំពត": "KAMPOT", "កណ្ដាល": "KANDAL", "កណ្តាល": "KANDAL", "កោះកុង": "KOH KONG", "ក្រចេះ": "KRATIE",
    "មណ្ឌលគិរី": "MONDULKIRI", "ភ្នំពេញ": "PHNOM PENH", "ព្រះវិហារ": "PREAH VIHEAR", "ព្រៃវែង": "PREY VENG",
    "ពោធិ៍សាត់": "PURSAT", "រតនគិរី": "RATANAKIRI", "សៀមរាប": "SIEM REAP", "ព្រះសីហនុ": "PREAH SIHANOUK",
    "ស្ទឹងត្រែង": "STUNG TRENG", "ស្វាយរៀង": "SVAY RIENG", "តាកែវ": "TAKEO", "ឧត្ដរមានជ័យ": "ODDAR MEANCHEY",
    "ឧត្តរមានជ័យ": "ODDAR MEANCHEY", "កែប": "KEP", "ប៉ៃលិន": "PAILIN", "ត្បូងឃ្មុំ": "TBOUNG KHMUM",
}
# Tiền tố cấp hành chính trên CMND (bỏ đi trước khi tra)
TIEN_TO = ["ភូមិ", "ឃុំ", "សង្កាត់", "ស្រុក", "ខណ្ឌ", "ក្រុង", "ខេត្ត", "រាជធានី"]


@lru_cache(maxsize=1)
def danh_muc() -> dict[str, str]:
    dm = dict(TINH)
    p = Path(os.environ.get("DIA_DANH_CSV", "data/dia_danh_campuchia.csv"))
    if p.is_file():
        with p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("khmer") and r.get("latin"):
                    dm[r["khmer"].strip()] = r["latin"].strip().upper()
    return dm


def _tach(text: str) -> list[str]:
    s = text
    for t in TIEN_TO:
        s = s.replace(t, " ")
    return [p for p in re.split(r"[\s,.;:/]+", s) if p and re.search(r"[ក-៿]", p)]


def chuyen_dia_chi(text_khmer: str) -> tuple[str, bool]:
    """Trả về (địa chỉ Latin in hoa từ nhỏ đến lớn + CAMBODIA, cần_xem_lại)."""
    dm = danh_muc()
    khoa = list(dm)
    ket_qua, thieu = [], False
    for phan in _tach(text_khmer):
        if phan in dm:
            ten = dm[phan]
        else:
            gan = difflib.get_close_matches(phan, khoa, n=1, cutoff=0.8)
            if gan:
                ten = dm[gan[0]]
            else:
                thieu = True
                continue
        if ten not in ket_qua:
            ket_qua.append(ten)
    if not ket_qua:
        return "", True
    return ", ".join(ket_qua + ["CAMBODIA"]), thieu
