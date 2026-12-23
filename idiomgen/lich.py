"""Đọc lịch content (Google Sheet, tab Content Calendar) qua link CSV công khai.
Lần đọc được gần nhất lưu ở data/calendar_cache.csv để dùng khi mất mạng."""
import csv
import io
import os
import re
import urllib.parse

import requests

from .common import DATA

CACHE = DATA / "calendar_cache.csv"

# tên cột trong sheet (dòng 1) -> khóa dùng trong code; thiếu tên thì lấy theo vị trí cột
COLS = {"ngay": ("Ngày đăng", 1), "trang_thai": ("Trạng thái", 4), "pillar": ("Pillar", 5),
        "angle": ("Angle", 6), "topic": ("Topic", 7), "doi_tuong": ("Đối tượng", 8),
        "idea": ("IDEA", 9), "direction": ("Direction", 10), "mood": ("Mood", 11),
        "format": ("Format", 12), "cta": ("CTA", 13), "link": ("Link tham chiếu", 14)}


def sheet_id(cfg):
    """ID Google Sheet lịch content: .env (LICH_SHEET_ID) trước, rồi tới config.yaml; trống = không dùng lịch."""
    return (os.environ.get("LICH_SHEET_ID") or cfg["lich"].get("sheet_id") or "").strip()


def _url(cfg):
    c = cfg["lich"]
    return (f"https://docs.google.com/spreadsheets/d/{sheet_id(cfg)}/gviz/tq?tqx=out:csv&sheet="
            + urllib.parse.quote(c["tab"]))


def fetch(cfg):
    """Trả về (danh sách dòng, nguồn). Đọc sheet; lỗi thì dùng bản lưu gần nhất."""
    err = None
    try:
        r = requests.get(_url(cfg), timeout=60)
        if r.status_code == 200 and "text/csv" in r.headers.get("content-type", ""):
            text = r.content.decode("utf-8")
            rows = _parse(text)
            if rows:
                DATA.mkdir(exist_ok=True)
                CACHE.write_text(text, encoding="utf-8")
                return rows, "sheet"
            err = "sheet không có dòng nào có ngày"
        else:
            err = (f"không đọc được sheet (mã {r.status_code}). Cần mở chia sẻ: "
                   "'Bất kỳ ai có đường liên kết' được xem")
    except requests.RequestException as e:
        err = f"lỗi mạng: {e}"
    if CACHE.exists():
        print(f"  ⚠️ {err}; dùng bản lưu {CACHE}")
        return _parse(CACHE.read_text(encoding="utf-8")), "cache"
    raise SystemExit(f"Không đọc được lịch content: {err}")


def _parse(text):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    head = [h.strip() for h in rows[0]]
    idx = {}
    for key, (name, pos) in COLS.items():
        found = [i for i, h in enumerate(head) if h.lower().startswith(name.lower())]
        idx[key] = found[0] if found else pos
    out = []
    for r in rows[1:]:
        item = {k: (r[i].strip() if i < len(r) else "") for k, i in idx.items()}
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", item["ngay"]):
            out.append(item)
    return out


def find(rows, date):
    for r in rows:
        if r["ngay"] == date:
            return r
    return None


def slide_count(row, default=5):
    m = re.search(r"(\d+)\s*ảnh", row.get("format", ""))
    return int(m.group(1)) if m else default


def app_cta(row, app="Hanzii"):
    """Chỉ lấy dòng CTA của app (vd 'Hanzii: Tra 4 từ ...')."""
    for line in row.get("cta", "").splitlines():
        if line.strip().lower().startswith(app.lower() + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def app_links(row, app="HANZII"):
    """Link tham chiếu chung ([MASTER]) và của app; bỏ link gắn tag app khác."""
    keep, tag = [], "MASTER"
    for line in row.get("link", "").splitlines():
        m = re.match(r"\s*\[([A-Z_]+)\]", line)
        if m:
            tag = m.group(1)
        if tag in ("MASTER", app) and line.strip():
            keep.append(line.strip())
    return "\n".join(keep)
