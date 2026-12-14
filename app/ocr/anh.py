"""Cắt ảnh giấy tờ, xoay thẳng, nén JPEG; tiền xử lý cho OCR."""
from __future__ import annotations

import cv2
import numpy as np

MUC_TIEU_KB = 300  # mục 6.1: ảnh đính kèm mục tiêu dưới 300 KB (để là cấu hình)
CANH_DAI_TOI_DA = 1600


def doc_anh(data: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Không đọc được ảnh (chỉ nhận JPG, PNG)")
    return img


def _sap_xep_goc(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype("float32")
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype="float32")


def tim_khung(img: np.ndarray) -> np.ndarray | None:
    """Tìm tứ giác lớn nhất (khung giấy tờ). Trả về 4 góc hoặc None nếu không chắc."""
    h, w = img.shape[:2]
    ty_le = 800 / max(h, w)
    nho = cv2.resize(img, None, fx=ty_le, fy=ty_le) if ty_le < 1 else img.copy()
    ty_le = min(ty_le, 1)
    xam = cv2.GaussianBlur(cv2.cvtColor(nho, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    canh = cv2.dilate(cv2.Canny(xam, 50, 150), np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(canh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    dien_tich = nho.shape[0] * nho.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        xap_xi = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        if len(xap_xi) == 4 and cv2.contourArea(xap_xi) > 0.3 * dien_tich:
            return _sap_xep_goc(xap_xi) / ty_le
    return None


def cat_thang(img: np.ndarray) -> np.ndarray:
    """Cắt sát khung giấy tờ và xoay thẳng; không tìm được khung thì giữ nguyên ảnh."""
    goc = tim_khung(img)
    if goc is None:
        return img
    tl, tr, br, bl = goc
    rong = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    cao = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    dich = np.array([[0, 0], [rong - 1, 0], [rong - 1, cao - 1], [0, cao - 1]], dtype="float32")
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(goc, dich), (rong, cao))


def nen_jpeg(img: np.ndarray, muc_tieu_kb: int = MUC_TIEU_KB) -> bytes:
    h, w = img.shape[:2]
    if max(h, w) > CANH_DAI_TOI_DA:
        tl = CANH_DAI_TOI_DA / max(h, w)
        img = cv2.resize(img, None, fx=tl, fy=tl, interpolation=cv2.INTER_AREA)
    for q in (90, 85, 80, 70, 60, 50, 40):
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
        if ok and len(buf) <= muc_tieu_kb * 1024:
            return buf.tobytes()
    # Vẫn lớn: thu nhỏ thêm
    img = cv2.resize(img, None, fx=0.7, fy=0.7, interpolation=cv2.INTER_AREA)
    return nen_jpeg(img, muc_tieu_kb) if max(img.shape[:2]) > 400 else buf.tobytes()


def bien_the_ocr(img: np.ndarray) -> list[np.ndarray]:
    """Các bản ảnh đã xử lý để OCR: phóng to; bỏ nền màu (hoa văn CCCD, nền cam đăng ký xe)."""
    lon = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC) if max(img.shape[:2]) < 1400 else img
    xam = cv2.cvtColor(lon, cv2.COLOR_BGR2GRAY)
    b, g, r = cv2.split(lon)
    sang = cv2.max(cv2.max(b, g), r)  # nền màu sáng lên, chữ đen giữ tối
    nhi_phan = cv2.adaptiveThreshold(sang, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15)
    return [xam, nhi_phan]


def doc_qr(img: np.ndarray) -> str:
    try:
        text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    except cv2.error:
        return ""
    return text or ""


def ghep_doc(imgs: list[np.ndarray]) -> np.ndarray:
    """Ghép các mặt giấy tờ theo chiều dọc thành một ảnh."""
    if len(imgs) == 1:
        return imgs[0]
    rong = min(i.shape[1] for i in imgs)
    phan = [cv2.resize(i, (rong, int(i.shape[0] * rong / i.shape[1])), interpolation=cv2.INTER_AREA) for i in imgs]
    return cv2.vconcat(phan)
