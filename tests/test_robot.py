"""Kiểm thử robot: phần hàng đợi với robot giả, phần điều khiển trang với trang giả lập (tests/mock_kv17)."""
import functools
import http.server
import os
import threading
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import CuaKhau, NhatKyNop, TrangThaiDong, TrangThaiLo
from app.robot import chay
from app.robot.kv17 import GiaoDienDoi, KetQuaKhai, Kv17, LoiDuLieu
from app.services import lo as lo_sv

MOCK = Path(__file__).parent / "mock_kv17"


def _lo_san_sang(db, so_xe=2):
    ck = db.scalar(select(CuaKhau).where(CuaKhau.ma_dia_diem_xep_hang == "45BDG01"))
    lo = lo_sv.tao_lo(db, date(2026, 12, 13), ck.id)
    ct = get_settings().storage_dir / "chung-tu" / "ct.pdf"
    ct.parent.mkdir(parents=True, exist_ok=True)
    ct.write_bytes(b"%PDF-1.4 test")
    lo.chung_tu_chung = "chung-tu/ct.pdf"
    dong = [
        "001099000123\t70H20131\t107800000001\t25000\t12/12/2026\t50000",
        "123456789\t3B1234\t107800000003\t24000\t13/12/2026\t24000",
    ][:so_xe]
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("\n".join(dong)))
    lo_sv.kiem_tra_lo(db, lo)
    assert all(d.trang_thai == TrangThaiDong.SAN_SANG for d in lo.dong), [d.ket_qua_kiem_tra for d in lo.dong]
    chay.bat_dau_lo(db, lo)
    db.commit()
    return lo


class RobotGia:
    def __init__(self, hanh_vi):
        self.hanh_vi = list(hanh_vi)  # mỗi phần tử: KetQuaKhai hoặc Exception
        self.da_khai = []
        self.tra_cuu_tra_ve = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def dang_nhap(self):
        pass

    def dam_bao_phien(self):
        pass

    def tra_cuu(self, *a):
        return self.tra_cuu_tra_ve

    def khai(self, du_lieu, **kw):
        self.da_khai.append(du_lieu["buoc_3"]["bien_kiem_soat"])
        hv = self.hanh_vi.pop(0)
        if isinstance(hv, Exception):
            raise hv
        return hv

    def chup(self, ten):
        return None


def test_chay_lo_thanh_cong(danh_muc):
    db = danh_muc
    lo = _lo_san_sang(db)
    rb = RobotGia([KetQuaKhai("2001/TXTN/HQCK-45BD/2026", "Chưa tiếp nhận", True),
                   KetQuaKhai("2002/TNTX/HQCK-45BD/2026", "Chưa tiếp nhận", True)])
    nghi = []
    chay.chay_lo(db, lo.id, lambda: rb, ngu=nghi.append)
    db.refresh(lo)
    assert lo.trang_thai == TrangThaiLo.XONG
    assert [d.trang_thai for d in lo.dong] == [TrangThaiDong.DA_NOP_HQ] * 2
    assert lo.dong[1].so_to_khai_hq == "2002/TNTX/HQCK-45BD/2026"
    assert rb.da_khai == ["70H20131", "3B1234"]
    assert len(nghi) == 1 and 3 <= nghi[0] <= 5  # nghỉ giữa hai xe


def test_chong_trung_khong_tao_moi(danh_muc):
    db = danh_muc
    lo = _lo_san_sang(db, 1)
    rb = RobotGia([])
    rb.tra_cuu_tra_ve = "1999/TXTN/HQCK-45BD/2026"
    chay.chay_lo(db, lo.id, lambda: rb, ngu=lambda s: None)
    assert rb.da_khai == []
    assert lo.dong[0].so_to_khai_hq == "1999/TXTN/HQCK-45BD/2026"
    assert lo.dong[0].trang_thai == TrangThaiDong.DA_NOP_HQ


def test_loi_du_lieu_va_giao_dien_doi(danh_muc):
    db = danh_muc
    lo = _lo_san_sang(db)
    rb = RobotGia([LoiDuLieu("Số giấy tờ không hợp lệ"), GiaoDienDoi("Không tìm thấy ô 'Số máy'")])
    chay.chay_lo(db, lo.id, lambda: rb, ngu=lambda s: None)
    db.refresh(lo)
    assert lo.dong[0].trang_thai == TrangThaiDong.LOI_DU_LIEU
    assert "không hợp lệ" in lo.dong[0].loi_cuoi
    assert lo.dong[1].trang_thai == TrangThaiDong.SAN_SANG  # chưa nộp, chờ sửa cấu hình
    assert lo.trang_thai == TrangThaiLo.TAM_DUNG and "Số máy" in lo.ly_do_dung
    assert db.scalars(select(NhatKyNop)).all()


def test_loi_mang_cho_thu_lai(danh_muc):
    db = danh_muc
    lo = _lo_san_sang(db, 1)
    d = lo.dong[0]
    rb = RobotGia([TimeoutError("trang không phản hồi")])
    dong = chay.lay_dong_ke_tiep(db, lo.id, "r1")
    assert dong.trang_thai == TrangThaiDong.DANG_KHAI
    assert chay.khai_mot_dong(db, dong, rb) == "he_thong"
    assert d.trang_thai == TrangThaiDong.CHO_THU_LAI and d.thu_lai_sau is not None
    # Chưa đến giờ thử lại thì không lấy
    assert chay.lay_dong_ke_tiep(db, lo.id, "r1") is None


def test_ba_xe_lien_tiep_loi_he_thong_thi_tam_dung(danh_muc):
    db = danh_muc
    lo = _lo_san_sang(db)
    # Thêm một lượt nữa để có 3 xe
    lo_sv.nhap_dong(db, lo, lo_sv.doc_bang("001099000123\t70H20131\t107800000009\t1000\t12/12/2026\t1000"))
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    rb = RobotGia([RuntimeError("500")] * 3)
    chay.chay_lo(db, lo.id, lambda: rb, ngu=lambda s: None)
    db.refresh(lo)
    assert lo.trang_thai == TrangThaiLo.TAM_DUNG and "liên tiếp" in lo.ly_do_dung


# --- Robot thật trên trang giả lập -------------------------------------------
@contextmanager
def _may_chu_gia():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(MOCK))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()


def _co_chromium():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            kw = {"executable_path": os.environ["PTXNC_CHROMIUM_PATH"]} if os.environ.get("PTXNC_CHROMIUM_PATH") else {}
            p.chromium.launch(**kw).close()
        return True
    except Exception:  # noqa: BLE001
        return False


can_trinh_duyet = pytest.mark.skipif(not _co_chromium(), reason="Chưa cài Chromium cho Playwright")


@can_trinh_duyet
def test_robot_khai_tren_trang_gia_lap(danh_muc, tmp_path):
    db = danh_muc
    lo = _lo_san_sang(db)
    with _may_chu_gia() as url:
        chay.chay_lo(db, lo.id, lambda: Kv17("user", "dung", base_url=url, thu_muc_anh=tmp_path),
                     ngu=lambda s: None)
    db.refresh(lo)
    for d in lo.dong:
        assert d.trang_thai == TrangThaiDong.DA_NOP_HQ, d.loi_cuoi
    assert lo.dong[0].so_to_khai_hq == "2000/TXTN/HQCK-45BD/2026"
    assert lo.dong[1].so_to_khai_hq == "2001/TNTX/HQCK-45BD/2026"
    assert lo.dong[0].trang_thai_hq == "Chưa tiếp nhận"


@can_trinh_duyet
def test_robot_sai_mat_khau(danh_muc, tmp_path):
    with _may_chu_gia() as url:
        with Kv17("user", "sai", base_url=url, thu_muc_anh=tmp_path) as rb:
            with pytest.raises(Exception, match="Đăng nhập không thành công"):
                rb.dang_nhap()
