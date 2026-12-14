"""Các file Excel: mẫu nhập lô, file template hàng hóa cho bảng 5.4, báo cáo lô."""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from ..models import DON_VI_SO_LUONG, DON_VI_TRONG_LUONG, LoKhai, TrangThaiDong
from .lo import COT_NHAP

_BOLD = Font(bold=True)
_FILL = PatternFill("solid", fgColor="DDEBF7")


def _bytes(wb: Workbook) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def mau_nhap_lo() -> bytes:
    """File mẫu để người dùng điền lô trong Excel rồi tải lên."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Lo"
    ws.append([nhan for _, nhan in COT_NHAP])
    for c in ws[1]:
        c.font = _BOLD
        c.fill = _FILL
    ws.append(["001099000123", "70H20131", "107812345670", 25000, "13/12/2026", 50000, "", "", "", "", "", ""])
    ws.append(["", "", "107812345681", 3000, "13/12/2026", 3000, "", "", "", "", "", "Cùng xe, tờ khai thứ hai"])
    for col in "ACE":
        for r in range(2, 200):
            ws[f"{col}{r}"].number_format = "@"
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 16
    ws.freeze_panes = "A2"
    hd = wb.create_sheet("HuongDan")
    for line in [
        "Mỗi dòng là một tờ khai hàng trên một lượt xe.",
        "Xe chở nhiều tờ khai: dòng tiếp theo để trống CCCD và biển số.",
        "Ngày tờ khai hàng và trọng lượng tờ khai chỉ cần nhập lần đầu; lần sau hệ thống tự lấy theo số tờ khai.",
        "Trọng lượng luôn tính bằng kg.",
        "Biển rơ moóc để trống thì dùng rơ moóc mặc định của xe.",
    ]:
        hd.append([line])
    return _bytes(wb)


def template_hang_hoa(du_lieu_to_khai: dict) -> bytes:
    """Sinh file theo mẫu template_hang_hoa_da_dang_ky_to_khai của PTVTXNC cho một xe.

    Sheet Template1: STT, Số tờ khai, Ngày tờ khai, Trọng lượng tờ khai, Trọng lượng trên xe, Ghi chú.
    Sheet Data: danh mục đơn vị số lượng và đơn vị trọng lượng.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Template1"
    ws.append(["STT", "Số tờ khai", "Ngày tờ khai", "Trọng lượng tờ khai", "Trọng lượng trên xe", "Ghi chú"])
    for h in du_lieu_to_khai["buoc_5"]["hang_hoa"]:
        ws.append(
            [
                h["stt"],
                str(h["so_to_khai"]),
                h["ngay_to_khai"],
                h["trong_luong_to_khai_kg"],
                h["trong_luong_tren_xe_kg"],
                h["ghi_chu"],
            ]
        )
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=3):
        for c in row:
            c.number_format = "@"  # giữ số 0 đầu của số tờ khai
    dv = DataValidation(type="textLength", operator="equal", formula1="12")
    dv.add("B2:B1000")
    ws.add_data_validation(dv)
    data = wb.create_sheet("Data")
    data.append(["Đơn vị số lượng", "Đơn vị trọng lượng"])
    for i in range(max(len(DON_VI_SO_LUONG), len(DON_VI_TRONG_LUONG))):
        data.append(
            [
                DON_VI_SO_LUONG[i] if i < len(DON_VI_SO_LUONG) else None,
                DON_VI_TRONG_LUONG[i] if i < len(DON_VI_TRONG_LUONG) else None,
            ]
        )
    return _bytes(wb)


# Cùng cột với file "Thống kê tờ khai" của PTVTXNC, thêm cột theo dõi của hệ thống mình.
COT_BAO_CAO = [
    "STT", "Số tờ khai", "Ngày tờ khai", "Đăng ký đi nhiều lần", "Họ và tên tài xế",
    "Địa chỉ thường trú tài xế", "Quốc tịch tài xế", "Số hộ chiếu/Giấy thông hành",
    "Ngày cấp giấy tài xế", "Nơi cấp Hộ chiếu/Giấy thông hành", "Biển kiểm soát",
    "Loại phương tiện vận tải", "Nhãn hiệu", "Số máy", "Số khung", "Nước đăng ký", "Màu",
    "Số chỗ ngồi", "Loại Container", "Số hiệu Container", "Số hiệu Container 2",
    "Biển kiểm soát Sơ-Mi Rơ-Moóc", "Số khung Sơ-Mi Rơ-Moóc", "Họ và tên chủ sở hữu",
    "Quốc tịch chủ sở hữu", "Địa chỉ chủ sở hữu", "Số giấy phép", "Ngày cấp giấy phép",
    "Cơ quan cấp", "Thời hạn của giấy phép", "Thời hạn cho phép", "Phạm vi hoạt động",
    "Ngày tái nhập/xuất", "Mục đích XNC", "Ghi chú", "Loại hình", "Cửa khẩu", "Trạng thái",
    "Địa điểm xếp/dỡ hàng", "Tên hàng", "Khối lượng/Số lượng", "Đơn vị tính",
    "Số tờ khai hàng", "Trạng thái hệ thống", "Giờ nộp", "Lỗi cuối",
]


def bao_cao_lo(lo: LoKhai) -> bytes:
    from .to_khai import dung_du_lieu_to_khai

    wb = Workbook()
    ws = wb.active
    ws.title = "ThongKeToKhai"
    ws.append(COT_BAO_CAO)
    for c in ws[1]:
        c.font = _BOLD
        c.fill = _FILL
    for d in lo.dong:
        p = d.snapshot or dung_du_lieu_to_khai(d)
        b1, b2, b3, b4, b5 = (p[f"buoc_{i}"] for i in range(1, 6))
        ws.append(
            [
                d.stt, d.so_to_khai_hq or "", b1["ngay_to_khai"], b1["dang_ky_di_nhieu_lan"],
                b2["ho_ten"], b2["dia_chi_thuong_tru"], b2["quoc_tich"], b2["so_giay_to"],
                b2["ngay_cap"], b2["noi_cap"], b3["bien_kiem_soat"], b3["loai_phuong_tien"],
                b3["nhan_hieu"], b3["so_may"], b3["so_khung"], b3["nuoc_dang_ky"], b3["mau_son"],
                b3["so_cho_ngoi"], b3["loai_container"], b3["container_1"], b3["container_2"],
                b3["bien_ro_mooc"], b3["so_khung_ro_mooc"], b3["chu_so_huu_ten"],
                b3["chu_so_huu_quoc_tich"], b3["chu_so_huu_dia_chi"], b4["so_giay_phep"],
                b4["ngay_cap"], b4["co_quan_cap"], b4["thoi_han"], b1["thoi_han_cho_phep"],
                b4["pham_vi_hoat_dong"], b1["ngay_tai_nhap_xuat"], b1["muc_dich_xnc"], b1["ghi_chu"],
                b1["ma_loai_hinh"], b1["cua_khau"], d.trang_thai_hq or "",
                b5["ten_dia_diem_xep_hang"], b5["ten_hang"], b5["tong_trong_luong_kg"], "Kg",
                "; ".join(h["so_to_khai"] for h in b5["hang_hoa"]),
                TrangThaiDong.NHAN.get(d.trang_thai, d.trang_thai),
                d.gio_nop.strftime("%d/%m/%Y %H:%M") if d.gio_nop else "", d.loi_cuoi or "",
            ]
        )
    return _bytes(wb)

