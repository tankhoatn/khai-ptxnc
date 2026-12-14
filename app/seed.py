"""Dữ liệu khởi tạo: cửa khẩu (mục 3.4) và giấy phép chung 9748/UBND-NC (mục 3.3)."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import CuaKhau, GiayPhep

DON_VI_HQ = "Hải quan cửa khẩu Phước Tân (CK Phước Tân, CK Vàm Trảng Trâu)"

CUA_KHAU = [
    dict(
        ten="CK Phước Tân",
        don_vi_hai_quan=DON_VI_HQ,
        cap_cua_khau="Phước Tân - Bosmon",
        pham_vi_hoat_dong="Việt Nam - Campuchia (Phước Tân - Bosmon)",
        ma_dia_diem_xep_hang="45BDG01",
        ten_dia_diem_xep_hang="CK PHUOC TAN",
    ),
    dict(
        ten="CK Vàm Trảng Trâu",
        don_vi_hai_quan=DON_VI_HQ,
        cap_cua_khau="Vàm Trảng Trâu - Don",
        pham_vi_hoat_dong="Việt Nam - Campuchia (Vàm Trảng Trâu - Don)",
        ma_dia_diem_xep_hang="45BDG02",
        ten_dia_diem_xep_hang="CK VAM TRANG TRAU",
    ),
]

GIAY_PHEP_CHUNG = dict(
    so_giay_phep="9748/UBND-NC",
    ngay_cap=date(2025, 12, 4),
    co_quan_cap="UBND tỉnh Tây Ninh",
    loai="Chung",
    # Anh Khoa chốt 13/12: thống nhất thời hạn 31/12/2027 cho mọi tờ khai (như trên form).
    # Để None nếu muốn tự tính 31/12 của năm khai.
    thoi_han_co_dinh=date(2027, 12, 31),
    mac_dinh=True,
)


def seed(db: Session) -> None:
    for ck in CUA_KHAU:
        if not db.scalar(select(CuaKhau).where(CuaKhau.ma_dia_diem_xep_hang == ck["ma_dia_diem_xep_hang"])):
            db.add(CuaKhau(**ck))
    if not db.scalar(select(GiayPhep).where(GiayPhep.so_giay_phep == GIAY_PHEP_CHUNG["so_giay_phep"])):
        db.add(GiayPhep(**GIAY_PHEP_CHUNG))
    db.commit()
