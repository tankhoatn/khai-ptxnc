"""Kiểm thử trích trường từ chữ OCR (dữ liệu giả, không dùng giấy tờ thật)."""
from datetime import date

import cv2
import numpy as np

from app.ocr import anh, khmer, phan_tich as pt


def test_cccd_vn():
    text = """CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
    Số định danh cá nhân/Personal identification number
    J001099000123 ^..
    Họ, chữ đệm và tên khai sinh / Full name: ` sa
    TY - XI nụ
    TRẦN VĂN BÌNH ° Am SV
    Ngày, tháng, năm sinh / Date of birth: 01/02/1990
    Quốc tịch / Nationality: Việt Nam"""
    r = pt.cccd_vn(text)
    assert r["so_giay_to"] == "001099000123"
    assert r["ho_ten"] == "TRẦN VĂN BÌNH"
    assert r["quoc_tich"] == "Việt Nam"


def test_cccd_mat_sau_va_qr():
    text = """Nơi thường trú / Place of residence: Ấp 1, Xã Phước Chỉ, Tây Ninh
    Ngày, tháng, năm cấp / Date of issue: 05/06/2022
    Có giá trị đến / Date of expiry: 01/02/2040"""
    r = pt.cccd_vn(text)
    assert r["ngay_cap"] == date(2022, 6, 5)
    assert r["ngay_het_han"] == date(2040, 2, 1)
    assert r["dia_chi_thuong_tru"].startswith("Ấp 1")
    q = pt.qr_cccd("001099000123|123456789|Trần Văn Bình|01021990|Nam|Ấp 1, Tây Ninh|05062022")
    assert q == {"so_giay_to": "001099000123", "ho_ten": "TRẦN VĂN BÌNH",
                 "dia_chi_thuong_tru": "Ấp 1, Tây Ninh", "ngay_cap": date(2022, 6, 5)}


def _mrz():
    so = "123456789"
    l1 = f"IDKHM{so}{pt.so_kiem_tra(so)}".ljust(30, "<")
    sinh, hh = "900102", "300101"
    l2 = f"{sinh}{pt.so_kiem_tra(sinh)}M{hh}{pt.so_kiem_tra(hh)}KHM".ljust(29, "<") + "0"
    l3 = "SOK<<DARA".ljust(30, "<")
    return l1, l2, l3


def test_mrz_cmnd_campuchia():
    l1, l2, l3 = _mrz()
    r = pt.cmnd_campuchia(f"rác\n{l1}\n{l2}\n{l3}\n", "សុពលភាព ០១/០១/២០២០ ដល់ ០១/០១/២០៣០")
    assert r["so_giay_to"] == "123456789"
    assert r["ho_ten"] == "SOK DARA"
    assert r["quoc_tich"] == "Vương quốc Campuchia" and r["noi_cap"] == "CAMBODIA"
    assert r["ngay_het_han"] == date(2030, 1, 1)
    assert r["ngay_cap"] == date(2020, 1, 1)
    assert r["canh_bao"] == []


def test_mrz_sai_so_kiem_tra_va_ngay_cap_suy_ra():
    l1, l2, l3 = _mrz()
    l1 = l1[:14] + str((int(l1[14]) + 1) % 10) + l1[15:]
    r = pt.cmnd_campuchia(f"{l1}\n{l2}\n{l3}")
    assert any("chữ số kiểm tra" in c for c in r["canh_bao"])
    assert r["ngay_cap"] == date(2020, 1, 1)  # hết hạn trừ 10 năm
    assert any("trừ 10 năm" in c for c in r["canh_bao"])


def test_so_khmer():
    assert pt.so_khmer("២៥/០៣/២០១៨") == "25/03/2018"


def test_dang_ky_xe_vn():
    text = """Tên chủ xe(Owner's full name):
    CÔNG TY TNHH VẬN TẢI AN
    Địa chỉ (Address):
    Ấp 2, Xã Phước Chỉ, Tây Ninh
    Nhãn hiệu(Brand):: HINO 2N  Số loại(Model code): FM8JW7A
    Loại xe(type): Đầu kéo  Màu sơn(Color): Trắng
    Số máy (Engine N°): _J08EUF12345
    Số khung(Chassis N°): LZFH25T45RD000001 "
    Trọng tải(Gross weight): 13470 kg  Số chỗ ngồi(Seats): 2
    KL toàn bộ (Total mass): 24000 kg  KL kéo theo(Towed mass): 37570 kg
    Biển số đăng ký (Number Plate)
    70H-201.31
    Giá trị đến ngày (date of expiry): 31/12/2049"""
    r = pt.dang_ky_xe_vn(text)
    assert r["bien_kiem_soat"] == "70H20131"
    assert r["nhan_hieu"] == "HINO" and r["so_loai"] == "FM8JW7A"
    assert r["loai"] == "Xe đầu kéo" and r["mau_son"] == "Trắng"
    assert r["so_may"] == "J08EUF12345" and r["so_khung"] == "LZFH25T45RD000001"
    assert r["trong_tai_kg"] == 13470 and r["so_cho_ngoi"] == 2
    assert r["kl_toan_bo_kg"] == 24000 and r["kl_keo_theo_kg"] == 37570
    assert r["dang_ky_het_han"] == date(2049, 12, 31)
    assert r["chu_so_huu_ten"] == "CÔNG TY TNHH VẬN TẢI AN"


def test_dang_ky_xe_campuchia():
    text = """Number Plate: 3H-0877
    PHNOM PENH
    Brand: HYUNDAI 11T
    Color: WHITE
    Owner Name: SOK DARA
    Address: KAMPONG CHAM
    Chassis No: KMCPB18TP5C000001
    Frame No: KMCPB18TP5C000001"""
    r = pt.dang_ky_xe_campuchia(text)
    assert r["bien_kiem_soat"] == "3H0877"
    assert r["nhan_hieu"] == "HYUNDAI" and r["mau_son"] == "Trắng"
    assert r["so_may"] == "NIL" and r["so_khung"] == "KMCPB18TP5C000001"
    assert r["chu_so_huu_ten"] == "SOK DARA"


def test_dia_chi_khmer():
    s, thieu = khmer.chuyen_dia_chi("ភូមិ ក ឃុំ ខ ខេត្តកំពង់ចាម")
    assert s == "KAMPONG CHAM, CAMBODIA" and thieu


def test_cat_va_nen_anh():
    img = np.full((900, 1200, 3), 40, np.uint8)  # nền tối
    cv2.rectangle(img, (200, 150), (1000, 650), (235, 235, 235), -1)  # "giấy tờ" sáng
    cat = anh.cat_thang(img)
    assert abs(cat.shape[1] - 800) < 20 and abs(cat.shape[0] - 500) < 20
    jpg = anh.nen_jpeg(np.random.randint(0, 255, (2400, 3200, 3), np.uint8))
    assert len(jpg) <= 300 * 1024
