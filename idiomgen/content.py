"""Bước 1: dùng Gemini viết nội dung chữ, rồi tự soát lỗi, rồi gắn pinyin chuẩn bằng pypinyin."""
import json
import os
import re
import time

import requests
from pypinyin import Style, pinyin

from .common import DATA, ROOT

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _gemini(prompt: str, cfg, keep_dict=False):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Thiếu GEMINI_API_KEY trong file .env (xem HUONG_DAN.md, mục 2).")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0},
    }
    last = None
    for model in cfg["gemini"]["models"]:
        for attempt in range(3):
            r = requests.post(API.format(model=model), json=body, timeout=120,
                              headers={"x-goog-api-key": key})
            if r.status_code in (404, 400) and "not found" in r.text.lower():
                last = f"{model}: không có"
                break  # thử model kế tiếp
            if r.status_code in (429, 500, 503):
                last = f"{model}: {r.status_code}"
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code != 200:
                raise SystemExit(f"Gemini lỗi {r.status_code}: {r.text[:500]}")
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            print(f"  (Gemini model: {model})")
            return _parse_json(text, keep_dict)
    raise SystemExit(f"Không gọi được Gemini ({last}). Thử lại sau ít phút hoặc đổi model trong config.yaml.")


def _parse_json(text: str, keep_dict=False):
    text = text.strip()
    text = re.sub(r"^```(json)?|```$", "", text, flags=re.M).strip()
    data = json.loads(text)
    if isinstance(data, dict) and not keep_dict:  # đôi khi AI bọc trong {"items": [...]}
        data = next(v for v in data.values() if isinstance(v, list))
    return data


def han_only(s: str) -> str:
    return "".join(ch for ch in s if "\u4e00" <= ch <= "\u9fff" or "\u3400" <= ch <= "\u4dbf")


def add_pinyin(item: dict):
    """Pinyin từng chữ bằng pypinyin (theo cụm từ nên xử lý được đa số chữ đa âm).
    So với pinyin AI đưa ra; nếu khác nhau thì đánh dấu để người duyệt xem lại."""
    chars = han_only(item["idiom"])
    item["idiom"] = chars
    py = [p[0] for p in pinyin(chars, style=Style.TONE, heteronym=False)]
    ai = item.get("pinyin", "").replace("·", " ").split()
    item["pinyin_list"] = py
    item["pinyin_warning"] = "" if [a.lower() for a in ai] == py else f"AI ghi '{' '.join(ai)}', pypinyin ghi '{' '.join(py)}' – kiểm tra lại"
    item["pinyin"] = " ".join(py)


def used_idioms() -> list:
    p = DATA / "used_idioms.txt"
    return p.read_text(encoding="utf-8").split() if p.exists() else []


def remember(items):
    DATA.mkdir(exist_ok=True)
    with open(DATA / "used_idioms.txt", "a", encoding="utf-8") as f:
        for it in items:
            f.write(it["idiom"] + "\n")


def used_themes() -> list:
    p = DATA / "used_themes.txt"
    return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def remember_theme(theme: str):
    DATA.mkdir(exist_ok=True)
    with open(DATA / "used_themes.txt", "a", encoding="utf-8") as f:
        f.write(theme.strip() + "\n")


_SEASONS = {1: "tháng 1, gần Tết", 2: "tháng 2, Tết và Valentine", 3: "tháng 3, có 8/3", 5: "tháng 5, mùa thi",
            6: "tháng 6, mùa thi, nghỉ hè", 9: "tháng 9, khai giảng, Trung thu", 10: "tháng 10, có 20/10",
            11: "tháng 11, có 20/11", 12: "tháng 12, Giáng sinh, cuối năm"}


def auto_theme(date: str, cfg) -> str:
    """Để Gemini tự nghĩ chủ đề mới, tránh các chủ đề đã dùng gần đây."""
    recent = used_themes()[-60:]
    tpl = (ROOT / "prompts" / "chon_chu_de.txt").read_text(encoding="utf-8")
    month = int(date[5:7])
    season = f", {_SEASONS[month]}" if month in _SEASONS else ""
    print("• Đang để AI tự chọn chủ đề…")
    themes = _gemini(tpl.format(n=5, date=date, season=season, avoid="; ".join(recent) or "(chưa có)"), cfg)
    low = {t.lower() for t in recent}
    themes = [t.strip() for t in themes if isinstance(t, str) and t.strip()]
    fresh = [t for t in themes if t.lower() not in low]
    if not (fresh or themes):
        raise ValueError("AI không trả chủ đề")
    return (fresh or themes)[0]


def generate(theme: str, count: int, cfg) -> list:
    tpl = (ROOT / "prompts" / "viet_noi_dung.txt").read_text(encoding="utf-8")
    avoid = "、".join(used_idioms()[-300:]) or "(chưa có)"
    print(f"• Đang viết {count} nội dung cho chủ đề: {theme}")
    items = _gemini(tpl.format(theme=theme, count=count, avoid=avoid), cfg)[:count]

    if cfg["gemini"].get("tu_kiem_tra", True):
        print("• Đang tự soát lỗi nội dung…")
        tpl2 = (ROOT / "prompts" / "kiem_tra.txt").read_text(encoding="utf-8")
        checked = _gemini(tpl2.format(items=json.dumps(items, ensure_ascii=False, indent=1)), cfg)
        if len(checked) == len(items):
            items = checked

    for i, it in enumerate(items, 1):
        it["id"] = i
        add_pinyin(it)
    return items
