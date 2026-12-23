"""Gửi bộ ảnh của ngày vào nhóm chat công ty qua bot (eChat).

Cấu hình trong .env:
  CHAT_API_BASE=https://...     địa chỉ máy chủ chat
  CHAT_BOT_TOKEN=...            token của bot
  CHAT_ID=...                   ID nhóm (bỏ trống nếu bot chỉ ở 1 nhóm)

Chạy:
  python send_chat.py                 gửi bộ ảnh hôm nay
  python send_chat.py --date 2026-12-20
  python send_chat.py --dry-run       chỉ liệt kê, không gửi
  python send_chat.py --force         gửi lại dù hôm đó đã gửi
  python send_chat.py --tim-nhom      liệt kê các nhóm có bot để lấy CHAT_ID
"""
import argparse
import os
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from idiomgen import common  # noqa: E402

MAX_FILES_PER_MESSAGE = 10


def base():
    url = os.environ.get("CHAT_API_BASE")
    if not url:
        raise SystemExit("Thiếu CHAT_API_BASE trong file .env (địa chỉ máy chủ chat)")
    return url.rstrip("/") + "/bot/v1"


def api(method, path, body=None):
    headers = {"Authorization": f"Bot {os.environ['CHAT_BOT_TOKEN']}"}
    for attempt in range(3):
        try:
            r = requests.request(method, base() + path, headers=headers, json=body, timeout=60)
            if r.ok:
                return r.json() if r.content else {}
            if 400 <= r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(f"{method} {path} lỗi {r.status_code}: {r.text[:300]}")
            print(f"  máy chủ lỗi {r.status_code}, thử lại…")
        except requests.RequestException as e:
            print(f"  mạng lỗi ({e}), thử lại…")
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{method} {path} thất bại sau 3 lần thử")


def upload(chat_id, path: Path):
    data = path.read_bytes()
    info = api("POST", "/files", {"chat_id": chat_id, "file_name": path.name,
                                  "mime": "image/png", "size": len(data)})
    r = requests.put(info["url"], data=data, timeout=120,
                     headers={"Content-Type": info.get("content_type", "image/png")})
    r.raise_for_status()
    api("POST", f"/files/{info['file_id']}/complete", {})
    return info["file_id"]


def find_chat_id():
    chat_id = os.environ.get("CHAT_ID")
    if chat_id:
        return chat_id
    groups = api("GET", "/chats")
    if len(groups) == 1:
        return groups[0]["id"]
    raise SystemExit("Bot đang ở " + str(len(groups)) + " nhóm; điền CHAT_ID trong .env "
                     "(xem bằng: python send_chat.py --tim-nhom)")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    common.load_env()
    p = argparse.ArgumentParser(description="Gửi bộ ảnh vào nhóm chat")
    p.add_argument("--date", help="ngày cần gửi, dạng 2026-12-18 (mặc định hôm nay)")
    p.add_argument("--dry-run", action="store_true", help="chỉ liệt kê, không gửi")
    p.add_argument("--force", action="store_true", help="gửi lại dù đã gửi")
    p.add_argument("--tim-nhom", action="store_true", help="liệt kê các nhóm có bot để lấy CHAT_ID")
    a = p.parse_args()

    if a.tim_nhom or not a.dry_run:
        if not os.environ.get("CHAT_BOT_TOKEN"):
            raise SystemExit("Thiếu CHAT_BOT_TOKEN trong file .env")
    if a.tim_nhom:
        print("Bot:", api("GET", "/me").get("name"))
        for c in api("GET", "/chats"):
            print(f"  CHAT_ID={c['id']}   ({c.get('title')}, {c.get('member_count')} thành viên)")
        return

    date = a.date or time.strftime("%Y-%m-%d")
    cn = common.OUT / f"CN-{date.replace('-', '')}_HANZII"  # bộ theo lịch content
    if sorted(cn.glob("S*.png")):
        folder = final = cn
        photos = sorted(cn.glob("S*.png"))
    else:  # bộ thành ngữ
        folder = common.day_dir(a.date)
        final = folder / "final"
        photos = sorted(final.glob("*.png")) if final.exists() else []
    if not photos:
        reason = common.OUT / "bo_qua" / f"{date}.txt"
        if reason.exists():
            print(f"• Hôm nay không gửi: {reason.read_text(encoding='utf-8').strip()}")
            return
        raise SystemExit(f"Không có ảnh trong {final}. Chạy 'python run.py all' trước.")
    cap_file = folder / "tin_nhan.txt"  # tin nhắn theo mẫu công ty; caption.txt có thêm phần giải thích
    if not cap_file.exists():
        cap_file = folder / "caption.txt"
    caption = cap_file.read_text(encoding="utf-8").strip() if cap_file.exists() else ""
    marker = folder / "da_gui.txt"

    print(f"• {len(photos)} ảnh trong {final}, chú thích {len(caption)} ký tự")
    if a.dry_run:
        for ph in photos:
            print("   ", ph.name)
        return
    if marker.exists() and not a.force:
        print(f"✓ Ngày {folder.name} đã gửi rồi ({marker.read_text(encoding='utf-8').strip()}). "
              "Dùng --force để gửi lại.")
        return

    chat_id = find_chat_id()
    ids = []
    for ph in photos:
        print(f"  tải lên {ph.name}…")
        ids.append(upload(chat_id, ph))
    for i in range(0, len(ids), MAX_FILES_PER_MESSAGE):
        body = {"file_ids": ids[i:i + MAX_FILES_PER_MESSAGE]}
        if i == 0 and caption:
            body["text"] = caption
        api("POST", f"/chats/{chat_id}/messages", body)
    marker.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    print(f"✓ Đã gửi {len(photos)} ảnh vào nhóm {chat_id}")


if __name__ == "__main__":
    main()
