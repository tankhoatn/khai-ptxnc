from datetime import date

from sqlalchemy import select

from app.models import CuaKhau, LoKhai, ToKhaiHang, TrangThaiDong
from app.services import lo as lo_sv
from app.services.excel import bao_cao_lo, template_hang_hoa
from app.services.to_khai import iso6346_hop_le

NGAY = date(2026, 12, 13)


def _lo(db, ma="45BDG01"):
    ck = db.scalar(select(CuaKhau).where(CuaKhau.ma_dia_diem_xep_hang == ma))
    lo = lo_sv.tao_lo(db, NGAY, ck.id)
    lo.chung_tu_chung = "chung-tu/x.pdf"
    return lo


def _ma(dong):
    return {l["ma"] for l in dong.ket_qua_kiem_tra or []}


BANG = (
    "Số CCCD/Hộ chiếu tài xế\tBiển số xe\tSố tờ khai hàng\tTrọng lượng trên xe (kg)\tNgày tờ khai hàng\tTrọng lượng tờ khai (kg)\n"
    "001099000123\t70H-201.31\t107800000001\t25 000\t12/12/2026\t50 000\n"
    "\t\t107800000002\t3000\t12/12/2026\t3000\n"
    "123456789\t3B-1234\t107800000003\t24000\t13/12/2026\t24000\n"
)


def test_nhap_va_kiem_tra_lo(danh_muc):
    db = danh_muc
    lo = _lo(db)
    kq = lo_sv.nhap_dong(db, lo, lo_sv.doc_bang(BANG))
    assert kq.so_luot == 2 and kq.so_to_khai_hang == 3 and not kq.loi
    lo_sv.kiem_tra_lo(db, lo)
    d1, d2 = lo.dong
    assert d1.bien_kiem_soat == "70H20131"
    assert d1.loai_hinh == "TXTN" and d2.loai_hinh == "TNTX"
    assert d1.khoi_luong_kg == 28000  # K21: 5.5 = tổng 5.4
    assert d1.ro_mooc.bien_kiem_soat == "70R01234"  # rơ moóc mặc định
    assert d1.trang_thai == TrangThaiDong.SAN_SANG, d1.ket_qua_kiem_tra
    assert d2.trang_thai == TrangThaiDong.SAN_SANG, d2.ket_qua_kiem_tra
    snap = d2.snapshot
    assert snap["buoc_1"]["loai_hinh"] == "Tạm nhập - Tái xuất"
    assert snap["buoc_3"]["so_may"] == "NIL"
    assert snap["buoc_4"]["so_giay_phep"] == "9748/UBND-NC"
    assert snap["buoc_4"]["ngay_cap"] == "04/12/2025"
    assert snap["buoc_4"]["thoi_han"] == "31/12/2027"
    assert snap["buoc_4"]["pham_vi_hoat_dong"] == "Việt Nam - Campuchia (Phước Tân - Bosmon)"
    assert snap["buoc_5"]["ma_dia_diem_xep_hang"] == "45BDG01"
    assert snap["buoc_5"]["ten_dia_diem_xep_hang"] == "CK PHUOC TAN"
    assert snap["buoc_1"]["thoi_han_cho_phep"] == 1
    # Tờ khai hàng đã vào danh mục, lần sau chỉ cần số
    assert db.scalar(select(ToKhaiHang).where(ToKhaiHang.so_to_khai == "107800000001")).trong_luong_kg == 50000


def test_thieu_danh_muc_va_tk_hang(danh_muc):
    db = danh_muc
    lo = _lo(db)
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("999999999999\t51E99999\t107800000009\t1000"))
    lo_sv.kiem_tra_lo(db, lo)
    d = lo.dong[0]
    assert d.trang_thai == TrangThaiDong.LOI_KIEM_TRA
    msgs = " ".join(l["thong_bao"] for l in d.ket_qua_kiem_tra)
    assert "chưa có trong danh mục" in msgs
    assert "107800000009" in msgs


def test_k14_trung_xe_cung_to_khai(danh_muc):
    db = danh_muc
    lo = _lo(db)
    dong = "001099000123\t70H20131\t107800000001\t1000\t12/12/2026\t50000\n"
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang(dong + dong))
    lo_sv.kiem_tra_lo(db, lo)
    assert "K14" not in _ma(lo.dong[0])
    assert "K14" in _ma(lo.dong[1])


def test_mot_xe_nhieu_luot_khac_hang(danh_muc):
    db = danh_muc
    lo = _lo(db)
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang(
        "001099000123\t70H20131\t107800000001\t1000\t12/12/2026\t50000\n"
        "001099000123\t70H20131\t107800000005\t1000\t12/12/2026\t50000\n"
    ))
    lo_sv.kiem_tra_lo(db, lo)
    assert all(d.trang_thai == TrangThaiDong.SAN_SANG for d in lo.dong)


def test_k18_k19_k20(danh_muc):
    db = danh_muc
    lo = _lo(db)
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang(
        "001099000123\t70H20131\t12345\t1000\t12/12/2026\t5000\n"
        "\t\t107800000007\t9000\t20/12/2026\t5000\n"
    ))
    lo_sv.kiem_tra_lo(db, lo)
    ma = _ma(lo.dong[0])
    assert {"K18", "K19", "K20"} <= ma


def test_k02_xe_vn_nil(danh_muc):
    db = danh_muc
    from app.services.to_khai import tim_xe
    xe = tim_xe(db, "70H20131")
    xe.so_may = "NIL"
    lo = _lo(db)
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("001099000123\t70H20131\t107800000001\t1000\t12/12/2026\t50000"))
    lo_sv.kiem_tra_lo(db, lo)
    assert "K02" in _ma(lo.dong[0])


def test_k15_thieu_chung_tu(danh_muc):
    db = danh_muc
    lo = _lo(db)
    lo.chung_tu_chung = None
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("001099000123\t70H20131\t107800000001\t1000\t12/12/2026\t50000"))
    lo_sv.kiem_tra_lo(db, lo)
    assert "K15" in _ma(lo.dong[0])


def test_canh_bao_can_xac_nhan(danh_muc):
    db = danh_muc
    lo = _lo(db)
    # K13: vượt KL kéo theo 40 000 kg -> cảnh báo
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("001099000123\t70H20131\t107800000001\t45000\t12/12/2026\t50000"))
    lo_sv.kiem_tra_lo(db, lo)
    d = lo.dong[0]
    assert d.trang_thai == TrangThaiDong.CHO_XAC_NHAN and "K13" in _ma(d)
    d.da_xac_nhan_canh_bao = True
    lo_sv.kiem_tra_lo(db, lo)
    assert d.trang_thai == TrangThaiDong.SAN_SANG


def test_iso6346():
    assert iso6346_hop_le("CSQU3054383")
    assert not iso6346_hop_le("CSQU3054384")


def test_excel(danh_muc):
    db = danh_muc
    lo = _lo(db, "45BDG02")
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang(BANG))
    lo_sv.kiem_tra_lo(db, lo)
    assert lo.dong[0].snapshot["buoc_5"]["ma_dia_diem_xep_hang"] == "45BDG02"
    from io import BytesIO
    from openpyxl import load_workbook
    wb = load_workbook(BytesIO(template_hang_hoa(lo.dong[0].snapshot)))
    ws = wb["Template1"]
    assert [c.value for c in ws[2]][:5] == [1, "107800000001", "12/12/2026", 50000, 25000]
    assert "Data" in wb.sheetnames
    wb2 = load_workbook(BytesIO(bao_cao_lo(lo)))
    assert wb2.active.max_row == 3
