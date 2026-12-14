from datetime import date

import pytest

from app import normalize as nz
from app.models import NOI_CAP_CPC, QT_CAMPUCHIA


def test_bien_so():
    assert nz.bien_so("77H-067.63") == "77H06763"
    assert nz.bien_so("4A-3211") == "4A3211"
    assert nz.bien_so(" 70h 201.31 (V)") == "70H20131"


def test_gon_va_hoa():
    assert nz.gon("  CK  PHUOC   TAN ") == "CK PHUOC TAN"
    assert nz.hoa("hino") == "HINO"
    assert nz.so_giay_to(" 062201814 ") == "062201814"


def test_nil():
    for v in ("NILL", "n/a", "nil", " NIL "):
        assert nz.so_may_khung(v) == "NIL"


def test_noi_cap_va_quoc_tich():
    for v in ("CAMBODIA", "CAMPUCHIA", "Cambodia"):
        assert nz.noi_cap(v) == NOI_CAP_CPC
    assert nz.quoc_tich("Campuchia") == QT_CAMPUCHIA
    assert nz.quoc_tich("KHM") == QT_CAMPUCHIA


def test_ten_dia_diem():
    assert nz.ten_dia_diem("CK  Phước Tân") == "CK PHUOC TAN"
    assert nz.ten_dia_diem("ck vàm trảng trâu") == "CK VAM TRANG TRAU"


def test_ngay_va_so():
    assert nz.parse_ngay("13/12/2026") == date(2026, 12, 13)
    assert nz.parse_ngay("2026-12-13") == date(2026, 12, 13)
    assert nz.fmt_ngay(date(2025, 12, 4)) == "04/12/2025"
    assert nz.parse_so("25 000") == 25000
    assert nz.parse_so("25.000") == 25000
    assert nz.parse_so("25,5") == 25.5
    assert nz.parse_so("26000kg") == 26000
    with pytest.raises(ValueError):
        nz.parse_ngay("32/13/2026")


def test_so_to_khai_hang_giu_so_0():
    assert nz.so_to_khai_hang("0107812345 67") == "010781234567"
    assert nz.so_to_khai_hang(107812345670.0) == "107812345670"
