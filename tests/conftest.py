import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="ptxnc-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp / 'test.db'}"
os.environ["SECRET_KEY_FILE"] = str(_tmp / "secret.key")
os.environ["STORAGE_DIR"] = str(_tmp / "storage")
os.environ["SESSION_SECRET"] = "test"

from datetime import date  # noqa: E402

import pytest  # noqa: E402

from app.db import Base, SessionLocal, engine, init_db  # noqa: E402
from app.models import (  # noqa: E402
    LOAI_DAU_KEO, LOAI_RO_MOOC, QT_CAMPUCHIA, QT_VIET_NAM, NguoiDung, PhuongTien, TaiXe,
)
from app.security import bam_mat_khau  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    init_db()
    s = SessionLocal()
    seed(s)
    yield s
    s.close()


@pytest.fixture()
def danh_muc(db):
    """Dữ liệu giả (không phải dữ liệu thật trong tài liệu)."""
    rm = PhuongTien(loai=LOAI_RO_MOOC, bien_kiem_soat="70R01234", nuoc_dang_ky=QT_VIET_NAM, nhan_hieu="CIMC",
                    so_khung="RMKHUNG0001", so_may="", chu_so_huu_ten="CONG TY A", chu_so_huu_quoc_tich=QT_VIET_NAM,
                    chu_so_huu_dia_chi="TAY NINH")
    db.add(rm)
    db.flush()
    xe_vn = PhuongTien(loai=LOAI_DAU_KEO, bien_kiem_soat="70H20131", nuoc_dang_ky=QT_VIET_NAM, nhan_hieu="HINO",
                       so_khung="LZFH25T45RD000001", so_may="WP12000001", mau_son="Trắng", so_cho_ngoi=2,
                       kl_keo_theo_kg=40000, chu_so_huu_ten="CONG TY A", chu_so_huu_quoc_tich=QT_VIET_NAM,
                       chu_so_huu_dia_chi="TAY NINH", ro_mooc_mac_dinh_id=rm.id)
    rm_cpc = PhuongTien(loai=LOAI_RO_MOOC, bien_kiem_soat="4A1111", nuoc_dang_ky=QT_CAMPUCHIA, nhan_hieu="CIMC",
                        so_khung="RMCPC0001", so_may="NIL", chu_so_huu_ten="SOK DARA",
                        chu_so_huu_quoc_tich=QT_CAMPUCHIA, chu_so_huu_dia_chi="KAMPONG CHAM, CAMBODIA")
    db.add_all([xe_vn, rm_cpc])
    db.flush()
    xe_cpc = PhuongTien(loai=LOAI_DAU_KEO, bien_kiem_soat="3B1234", nuoc_dang_ky=QT_CAMPUCHIA, nhan_hieu="HYUNDAI",
                        so_khung="KMCPB18TP5C000001", so_may="NIL", mau_son="Trắng", so_cho_ngoi=2,
                        chu_so_huu_ten="SOK DARA", chu_so_huu_quoc_tich=QT_CAMPUCHIA,
                        chu_so_huu_dia_chi="KAMPONG CHAM, CAMBODIA", ro_mooc_mac_dinh_id=rm_cpc.id)
    tx_vn = TaiXe(ho_ten="NGUYEN VAN A", quoc_tich=QT_VIET_NAM, loai_giay_to="CCCD", so_giay_to="001099000123",
                  ngay_cap=date(2022, 1, 1), noi_cap="Cục Quản lý Hành chính về trật tự xã hội",
                  dia_chi_thuong_tru="TAY NINH")
    tx_cpc = TaiXe(ho_ten="SOK DARA", quoc_tich=QT_CAMPUCHIA, loai_giay_to="CMND", so_giay_to="123456789",
                   ngay_cap=date(2020, 1, 1), ngay_het_han=date(2030, 1, 1), noi_cap="CAMBODIA",
                   dia_chi_thuong_tru="KAMPONG CHAM, CAMBODIA")
    db.add_all([xe_cpc, tx_vn, tx_cpc])
    db.add(NguoiDung(ten_dang_nhap="khai", mat_khau_bam=bam_mat_khau("matkhau123"), ho_ten="NGUOI KHAI"))
    db.commit()
    return db
