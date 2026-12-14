from fastapi.testclient import TestClient

from app.main import app
from app.models import NguoiDung
from app.security import giai_ma


def _client():
    c = TestClient(app)
    r = c.post("/dang-nhap", data={"ten_dang_nhap": "khai", "mat_khau": "matkhau123"}, follow_redirects=False)
    assert r.status_code == 303
    return c


def test_can_dang_nhap(danh_muc):
    c = TestClient(app)
    r = c.get("/lo", follow_redirects=False)
    assert r.headers["location"] == "/dang-nhap"
    r = c.post("/dang-nhap", data={"ten_dang_nhap": "khai", "mat_khau": "sai"})
    assert "Sai tên đăng nhập" in r.text


def test_luong_lo(danh_muc):
    c = _client()
    c.post("/cua-khau-lam-viec", data={"cua_khau_id": 1})
    r = c.post("/lo", data={"ngay_khai": "13/12/2026"}, follow_redirects=False)
    url = r.headers["location"]
    c.post(f"{url}/chung-tu", files={"tep": ("ct.pdf", b"%PDF-1.4 test", "application/pdf")})
    r = c.post(f"{url}/nhap", data={"bang": "001099000123\t70H20131\t107800000001\t25000\t12/12/2026\t50000"})
    assert r.status_code == 200
    assert "Sẵn sàng" in r.text and "NGUYEN VAN A" in r.text
    r = c.get(f"{url}/bao-cao.xlsx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    for p in ["/danh-muc/tai-xe", "/danh-muc/phuong-tien", "/danh-muc/to-khai-hang", "/danh-muc/giay-phep",
              "/danh-muc/cua-khau", "/tai-khoan", "/lo/mau-nhap.xlsx", "/danh-muc/tai-xe/moi"]:
        assert c.get(p).status_code == 200, p


def test_them_tai_xe_chuan_hoa(danh_muc):
    c = _client()
    r = c.post("/danh-muc/tai-xe/luu", data={
        "ho_ten": "  tran   van b ", "quoc_tich": "Việt Nam", "loai_giay_to": "CCCD",
        "so_giay_to": "001-099-000-999", "ngay_cap": "01/02/2023", "noi_cap": "",
        "dia_chi_thuong_tru": "Tay Ninh", "hoat_dong": "on"})
    assert r.status_code == 200 and "TRAN VAN B" in r.text and "001099000999" in r.text


def test_xe_campuchia_so_may_nil(danh_muc):
    c = _client()
    c.post("/danh-muc/phuong-tien/luu", data={
        "loai": "Xe đầu kéo", "bien_kiem_soat": "3H-0877", "nuoc_dang_ky": "Vương quốc Campuchia",
        "nhan_hieu": "hyundai", "so_may": "", "so_khung": "kmc123", "chu_so_huu_ten": "a",
        "chu_so_huu_quoc_tich": "Vương quốc Campuchia", "chu_so_huu_dia_chi": "PHNOM PENH"})
    from app.services.to_khai import tim_xe
    danh_muc.expire_all()
    xe = tim_xe(danh_muc, "3H0877")
    assert xe.so_may == "NIL" and xe.nhan_hieu == "HYUNDAI"


def test_mat_khau_hq_ma_hoa(danh_muc):
    c = _client()
    c.post("/tai-khoan/hai-quan", data={"hq_ten_dang_nhap": "user01", "hq_mat_khau": "bimat!"})
    danh_muc.expire_all()
    nd = danh_muc.query(NguoiDung).filter_by(ten_dang_nhap="khai").one()
    assert nd.hq_mat_khau_ma_hoa and "bimat" not in nd.hq_mat_khau_ma_hoa
    assert giai_ma(nd.hq_mat_khau_ma_hoa) == "bimat!"
    assert "bimat" not in c.get("/tai-khoan").text


def test_them_tai_xe_tu_anh(danh_muc):
    import cv2
    import numpy as np

    c = _client()
    img = np.full((500, 800, 3), 255, np.uint8)
    cv2.putText(img, "001099000777", (40, 200), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3)
    ok, buf = cv2.imencode(".jpg", img)
    r = c.post("/anh-giay-to", data={"loai": "cccd_vn"}, files={"tep": ("cccd.jpg", buf.tobytes(), "image/jpeg")})
    assert r.status_code == 200 and 'name="anh_id"' in r.text
    import re
    anh_id = re.search(r'name="anh_id" value="(\d+)"', r.text).group(1)
    r = c.post("/danh-muc/tai-xe/luu", data={
        "anh_id": anh_id, "ho_ten": "LE VAN C", "quoc_tich": "Việt Nam", "loai_giay_to": "CCCD",
        "so_giay_to": "001099000777", "ngay_cap": "01/02/2023", "dia_chi_thuong_tru": "Tay Ninh", "hoat_dong": "on"})
    assert r.status_code == 200
    from app.models import AnhGiayTo, TaiXe
    danh_muc.expire_all()
    tx = danh_muc.query(TaiXe).filter_by(so_giay_to="001099000777").one()
    anh = danh_muc.get(AnhGiayTo, int(anh_id))
    assert tx.anh_giay_to == anh.anh_da_cat and anh.doi_tuong_id == tx.id
