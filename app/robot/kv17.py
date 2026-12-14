"""Điều khiển trình duyệt trên PTVTXNC (kv17.kbhaiquan.vn) bằng Playwright.

Lớp này chỉ biết thao tác trên trang; việc chọn dòng, ghi trạng thái, thử lại nằm ở chay.py.
Vị trí các ô lấy từ form_kv17.json (mục 7.3), nên khi Hải quan đổi giao diện chỉ sửa file đó.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, TimeoutError as PWTimeout, sync_playwright

CAU_HINH_MAC_DINH = Path(__file__).with_name("form_kv17.json")
CHO_TOI_DA_MS = 60_000  # mục 7.4: trang không phản hồi quá 60 giây


# --- Các loại lỗi (bảng mục 7.4) -------------------------------------------
class LoiRobot(Exception):
    pass


class LoiDuLieu(LoiRobot):
    """Hải quan báo lỗi dữ liệu, giá trị danh mục không có trên form, tệp bị từ chối."""


class HetPhien(LoiRobot):
    """Bị đưa về trang đăng nhập."""


class CanXacMinh(LoiRobot):
    """Trang đăng nhập có thêm bước xác minh (CAPTCHA/OTP). Robot không vượt, dừng lô."""


class GiaoDienDoi(LoiRobot):
    """Không tìm thấy ô hoặc nút theo cấu hình."""


class LoiMang(LoiRobot):
    """Mạng chậm, hết thời gian chờ."""


class KhongRoDaNop(LoiRobot):
    """Mất kết nối ngay sau khi bấm nộp."""


@dataclass
class KetQuaKhai:
    so_to_khai: str | None
    trang_thai_hq: str | None
    da_nop: bool  # False = chỉ lưu nháp


def _khong_dau(s: str) -> str:
    s = (s or "").replace("Đ", "D").replace("đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().upper()


def lay(du_lieu: dict, duong_dan: str) -> Any:
    v: Any = du_lieu
    for k in duong_dan.split("."):
        v = v.get(k) if isinstance(v, dict) else None
    return v


def chuoi(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


class Kv17:
    def __init__(self, ten_dang_nhap: str, mat_khau: str, *, cau_hinh: Path | dict | None = None,
                 base_url: str | None = None, headless: bool = True, thu_muc_anh: Path | None = None):
        if isinstance(cau_hinh, dict):
            self.ch = cau_hinh
        else:
            self.ch = json.loads(Path(cau_hinh or CAU_HINH_MAC_DINH).read_text(encoding="utf-8"))
        self.base = (base_url or os.environ.get("KV17_BASE_URL") or self.ch["base_url"]).rstrip("/")
        self._ten = ten_dang_nhap
        self._mk = mat_khau
        self.headless = headless
        self.thu_muc_anh = thu_muc_anh or Path("storage/anh-robot")
        self._pw = None
        self._browser: Browser | None = None
        self.page: Page | None = None
        self.canh_bao: list[str] = []

    # --- vòng đời --------------------------------------------------------
    def __enter__(self) -> "Kv17":
        self._pw = sync_playwright().start()
        kw: dict = {"headless": self.headless}
        if os.environ.get("PTXNC_CHROMIUM_PATH"):
            kw["executable_path"] = os.environ["PTXNC_CHROMIUM_PATH"]
        self._browser = self._pw.chromium.launch(**kw)
        ctx = self._browser.new_context(locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh",
                                        viewport={"width": 1366, "height": 900})
        ctx.set_default_timeout(CHO_TOI_DA_MS)
        self.page = ctx.new_page()
        return self

    def __exit__(self, *exc) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()

    # --- tiện ích --------------------------------------------------------
    def _url(self, duong_dan: str) -> str:
        return self.base + duong_dan

    def _di(self, duong_dan: str) -> None:
        try:
            self.page.goto(self._url(duong_dan), wait_until="domcontentloaded")
        except PWTimeout as exc:
            raise LoiMang(f"Không mở được {duong_dan}") from exc

    def chup(self, ten: str) -> str | None:
        """Chụp ảnh màn hình, trả về đường dẫn."""
        if not self.page:
            return None
        self.thu_muc_anh.mkdir(parents=True, exist_ok=True)
        p = self.thu_muc_anh / f"{ten}.png"
        try:
            self.page.screenshot(path=str(p), full_page=True)
        except Exception:  # noqa: BLE001 — ảnh chỉ để tham khảo
            return None
        return str(p)

    def _dang_o_trang_dang_nhap(self) -> bool:
        return self.page.locator(self.ch["dang_nhap"]["o_mat_khau"]).count() > 0

    def _kiem_xac_minh(self) -> None:
        if any(self.page.locator(sel).count() > 0 for sel in self.ch["dang_nhap"]["dau_hieu_xac_minh"]):
            raise CanXacMinh("Trang đăng nhập yêu cầu xác minh; cần đăng nhập tay")

    # --- đăng nhập -------------------------------------------------------
    def dang_nhap(self) -> None:
        dn = self.ch["dang_nhap"]
        self._di(dn["duong_dan"])
        if not self._dang_o_trang_dang_nhap():
            return
        self._kiem_xac_minh()
        self.page.locator(dn["o_ten"]).first.fill(self._ten)
        self.page.locator(dn["o_mat_khau"]).first.fill(self._mk)
        self.page.locator(dn["nut"]).first.click()
        try:
            self.page.locator(dn["dau_hieu_da_dang_nhap"]).first.wait_for(timeout=20_000)
        except PWTimeout:
            self._kiem_xac_minh()
            loi = self._doc_loi()
            raise LoiRobot("Đăng nhập không thành công" + (f": {loi}" if loi else "")) from None

    def dam_bao_phien(self) -> None:
        """Kiểm tra phiên trước mỗi xe; hết hạn thì đăng nhập lại."""
        self._di(self.ch["tra_cuu"]["duong_dan"])
        if self._dang_o_trang_dang_nhap():
            self.dang_nhap()

    def _kiem_phien(self) -> None:
        if self._dang_o_trang_dang_nhap():
            raise HetPhien("Bị đưa về trang đăng nhập")

    # --- tra cứu chống trùng (mục 7.2 bước 3) -------------------------------
    def tra_cuu(self, bien_so: str, ngay: str, ma_loai_hinh: str, ds_so_tk: list[str]) -> str | None:
        """Tìm tờ khai đã nộp cùng biển số, ngày, loại hình và cùng các số tờ khai hàng."""
        tc = self.ch["tra_cuu"]
        self._di(tc["duong_dan"])
        self._kiem_phien()
        o = self.page.locator(tc["o_tim"]).first
        if o.count() == 0:
            raise GiaoDienDoi("Không thấy ô tìm ở trang Tra cứu tờ khai")
        o.fill(bien_so)
        o.press("Enter")
        self.page.wait_for_load_state("networkidle")
        mau = re.compile(self.ch["mau_so_to_khai"])
        for i in range(self.page.locator(tc["dong_ket_qua"]).count()):
            text = self.page.locator(tc["dong_ket_qua"]).nth(i).inner_text()
            if bien_so not in text.replace("-", "").replace(".", "") or ngay not in text or ma_loai_hinh not in text:
                continue
            if ds_so_tk and not all(s in text for s in ds_so_tk):
                # Danh sách tờ khai hàng không hiện ở trang tra cứu: chỉ coi là trùng khi khớp đủ
                continue
            m = mau.search(text)
            if m:
                return m.group(0)
        return None

    # --- điền form -------------------------------------------------------
    def _o_theo_nhan(self, nhan: str) -> Locator | None:
        """Tìm ô nhập đứng sau nhãn có chứa chữ `nhan`."""
        p = self.page
        nhan_el = p.get_by_text(nhan, exact=False)
        n = nhan_el.count()
        for i in range(n):
            el = nhan_el.nth(i)
            if not el.is_visible():
                continue
            o = el.locator(
                "xpath=following::*[self::input[not(@type='hidden') and not(@type='file')] or self::select "
                "or self::textarea or @role='combobox'][1]"
            )
            if o.count() and o.first.is_visible():
                return o.first
        return None

    def _gia_tri_hien(self, o: Locator) -> str:
        tag = o.evaluate("e => e.tagName.toLowerCase()")
        if tag == "select":
            return o.evaluate("e => e.options[e.selectedIndex] ? e.options[e.selectedIndex].text : ''")
        if tag in ("input", "textarea"):
            return o.input_value()
        return o.inner_text()

    def _chon(self, o: Locator, gia_tri: str) -> None:
        tag = o.evaluate("e => e.tagName.toLowerCase()")
        if tag == "select":
            nhan = [t.strip() for t in o.locator("option").all_inner_texts()]
            khop = next((t for t in nhan if _khong_dau(t) == _khong_dau(gia_tri)), None)
            khop = khop or next((t for t in nhan if _khong_dau(gia_tri) in _khong_dau(t)), None)
            if khop is None:
                raise LoiDuLieu(f"Form không có lựa chọn {gia_tri!r}")
            o.select_option(label=khop)
            return
        # Ô chọn kiểu thư viện giao diện: bấm, gõ, chọn mục trong danh sách
        o.click()
        if tag == "input" and o.is_editable():
            o.fill(gia_tri)
        muc = self.page.get_by_role("option", name=gia_tri)
        if muc.count() == 0:
            muc = self.page.locator(f"li:has-text('{gia_tri}'), [role=option]:has-text('{gia_tri}')")
        if muc.count() == 0:
            raise LoiDuLieu(f"Form không có lựa chọn {gia_tri!r}")
        muc.first.click()

    def _dien(self, truong: dict, gia_tri: str) -> None:
        o = self._o_theo_nhan(truong["nhan"])
        if o is None:
            if truong.get("bat_buoc", True):
                raise GiaoDienDoi(f"Không tìm thấy ô {truong['nhan']!r}")
            self.canh_bao.append(f"Không thấy ô {truong['nhan']!r}, bỏ qua")
            return
        if not gia_tri and not truong.get("bat_buoc", True):
            return
        if truong["kieu"] == "select":
            if _khong_dau(self._gia_tri_hien(o)) != _khong_dau(gia_tri):
                self._chon(o, gia_tri)
        else:
            if not o.is_editable():
                if _khong_dau(self._gia_tri_hien(o)) == _khong_dau(gia_tri):
                    return
                raise LoiDuLieu(f"Ô {truong['nhan']!r} không sửa được và khác dữ liệu")
            o.fill(gia_tri)
            if truong["kieu"] == "date":
                o.press("Tab")
        # Đọc lại, so với dữ liệu gửi đi (mục 7.2 bước 4)
        hien = self._gia_tri_hien(o)
        if _khong_dau(hien) != _khong_dau(gia_tri) and _khong_dau(gia_tri) not in _khong_dau(hien):
            raise LoiDuLieu(f"Ô {truong['nhan']!r} hiện {hien!r}, khác dữ liệu {gia_tri!r}")

    def _tra_kinh_lup(self, cfg: dict, khoa: str) -> bool:
        """Bấm nút tìm cạnh ô (kính lúp) và chọn bản ghi đã lưu trên PTVTXNC. Không thấy thì gõ tay."""
        o = self._o_theo_nhan(cfg["nhan"])
        if o is None or not khoa:
            return False
        try:
            nut = o.locator("xpath=following::*[self::button or self::span or self::i][1]")
            if nut.count() == 0 or not nut.first.is_visible():
                return False
            nut.first.click(timeout=3000)
            hop = self.page.locator(cfg["hop_thoai"]).first
            hop.wait_for(timeout=5000)
            hop.locator(cfg["o_tim"]).first.fill(khoa)
            hop.locator(cfg["o_tim"]).first.press("Enter")
            self.page.wait_for_timeout(1000)
            dong = hop.locator(cfg["dong"]).filter(has_text=khoa)
            if dong.count() == 0:
                self.page.keyboard.press("Escape")
                return False
            dong.first.click()
            return True
        except PWTimeout:
            self.page.keyboard.press("Escape")
            return False

    def _doc_loi(self) -> str:
        loi = self.page.locator(self.ch["thong_bao_loi"])
        texts = [t.strip() for t in loi.all_inner_texts() if t.strip()]
        return "; ".join(dict.fromkeys(texts))

    def _bam(self, ten_nut: str) -> None:
        nut = self.page.locator(self.ch["nut"][ten_nut]).first
        if nut.count() == 0:
            raise GiaoDienDoi(f"Không thấy nút {ten_nut}")
        nut.click()
        self.page.wait_for_load_state("networkidle")
        self._kiem_phien()

    def _bang_hang_hoa(self, cfg: dict, du_lieu: dict, tep_template: str | None) -> None:
        hang = du_lieu["buoc_5"]["hang_hoa"]
        if not hang:
            return
        o_tep = self.page.locator(cfg["nut_nhap_excel"]) if cfg.get("nut_nhap_excel") else None
        if tep_template and o_tep is not None and o_tep.count():
            o_tep.first.set_input_files(tep_template)
            self.page.wait_for_load_state("networkidle")
            return
        for h in hang:
            them = self.page.locator(cfg["nut_them"]).first
            if them.count() == 0:
                raise GiaoDienDoi("Không thấy nút + ở bảng 5.4")
            them.click()
            dong = self.page.locator(cfg["dong_cuoi"]).first
            o = dong.locator("input")
            if o.count() < len(cfg["cot"]):
                raise GiaoDienDoi("Dòng mới ở bảng 5.4 không đủ ô")
            for i, cot in enumerate(cfg["cot"]):
                o.nth(i).fill(chuoi(h[cot]))

    def _dinh_kem(self, cfg: dict, du_lieu: dict, goc: Path) -> None:
        for muc, chon in cfg.items():
            teps = [str(goc / t) for t in du_lieu["buoc_6"].get(muc, []) if t]
            if not teps:
                continue
            o = self.page.locator(chon).first.locator("xpath=following::input[@type='file'][1]")
            if o.count() == 0:
                raise GiaoDienDoi(f"Không thấy ô tải tệp mục {muc}")
            o.set_input_files(teps)
            self.page.wait_for_load_state("networkidle")
            loi = self._doc_loi()
            if loi:
                raise LoiDuLieu(f"Tệp mục {muc} bị từ chối: {loi}")

    def khai(self, du_lieu: dict, *, nop: bool = True, tep_template: str | None = None,
             thu_muc_tep: Path = Path(".")) -> KetQuaKhai:
        """Mở form mới, điền 6 bước, đính kèm, bấm Lưu và nộp (hoặc Lưu nháp)."""
        self.canh_bao = []
        ma = du_lieu["buoc_1"]["ma_loai_hinh"]
        self._di(self.ch["form_moi"][ma])
        self._kiem_phien()
        for buoc in self.ch["buoc"]:
            if buoc.get("tra_cuu"):
                self._tra_kinh_lup(buoc["tra_cuu"], chuoi(lay(du_lieu, buoc["tra_cuu"]["khoa"])))
            for t in buoc.get("truong", []):
                self._dien(t, chuoi(lay(du_lieu, t["nguon"])))
            if buoc.get("bang_hang_hoa"):
                self._bang_hang_hoa(buoc["bang_hang_hoa"], du_lieu, tep_template)
            if buoc.get("dinh_kem"):
                self._dinh_kem(buoc["dinh_kem"], du_lieu, thu_muc_tep)
                break  # bước 6 không có nút Lưu và tiếp tục
            self._bam("luu_va_tiep_tuc")
            loi = self._doc_loi()
            if loi:
                raise LoiDuLieu(f"Bước {buoc['so']}: {loi}")

        try:
            self._bam("luu_va_nop" if nop else "luu_nhap")
        except PWTimeout as exc:
            raise KhongRoDaNop("Không nhận được phản hồi sau khi bấm nộp") from exc
        loi = self._doc_loi()
        if loi:
            raise LoiDuLieu(f"Khi nộp: {loi}")
        text = self.page.locator("body").inner_text()
        m = re.search(self.ch["mau_so_to_khai"], text)
        if not m and nop:
            raise KhongRoDaNop("Đã bấm nộp nhưng không đọc được số tờ khai")
        trang_thai = None
        for tt in ("Chưa tiếp nhận", "Đã tiếp nhận", "Đã hoàn thành thủ tục"):
            if tt in text:
                trang_thai = tt
                break
        return KetQuaKhai(so_to_khai=m.group(0) if m else None, trang_thai_hq=trang_thai, da_nop=nop)
