"""Tiện ích dùng chung: đọc cấu hình, khóa API, thư mục ngày."""
import datetime as dt
import json
import os
import random
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
DATA = ROOT / "data"
OUT = ROOT / "out"


def load_env():
    """Đọc file .env (KEY=VALUE) vào biến môi trường nếu chưa có."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def day_dir(date: str | None = None) -> Path:
    date = date or dt.date.today().isoformat()
    d = OUT / date
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p: Path, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def day_settings(cfg, folder: Path):
    """Phong cách vẽ + bảng màu của ngày. Bốc 1 lần rồi lưu lại để cả bộ đồng nhất."""
    p = folder / "settings.json"
    old = read_json(p) if p.exists() else None
    if old and all(b.keys() <= old["palette"].keys() for b in cfg["bo_cuc"]["bang_mau"]):
        return old
    rng = random.Random(folder.name)
    styles = cfg["ve_anh"]["danh_sach_phong_cach"]
    name = cfg["ve_anh"]["phong_cach"]
    if name == "random" or name not in styles:
        name = rng.choice(sorted(styles))
    s = {
        "style_name": name,
        "style": styles[name],
        "palette": rng.choice(cfg["bo_cuc"]["bang_mau"]),
    }
    if old:  # ngày cũ lưu bảng màu đời trước: chỉ thay bảng màu, giữ phong cách vẽ
        s = {**old, "palette": s["palette"]}
    write_json(p, s)
    return s
