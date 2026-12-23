"""Dây chuyền ảnh thành ngữ tiếng Trung – chạy:  python run.py --help

Quy trình mỗi ngày:
  python run.py all                       (Thứ 2-6 làm theo lịch content Hanzii; ngày không có trong lịch
                                           thì làm bộ thành ngữ; cuối tuần nghỉ)
  python run.py lich --date 2026-12-23    làm bộ theo lịch cho 1 ngày  (-> out/CN-20261223_HANZII/)
  python run.py lich --date 2026-12-23 --ghep   sửa content.json xong thì ghép lại ảnh, không gọi AI
  python run.py all --theme "dân văn phòng"   (tự đặt chủ đề)
hoặc từng bước để duyệt kỹ:
  python run.py content --theme "..."   -> out/<ngày>/content.json  (mở ra sửa nếu muốn)
  python run.py images                   -> out/<ngày>/art/
  python run.py compose                  -> out/<ngày>/final/ + xem_truoc.html + .zip
  python run.py redo 3                   -> vẽ lại hình số 3 rồi ghép lại
"""
import argparse
import datetime as dt
import html
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from idiomgen import carousel, common, compose, content, images, lich, preview  # noqa: E402


def pick_theme(cfg, date):
    themes = cfg["chu_de"]
    return themes[dt.date.fromisoformat(date).toordinal() % len(themes)]


def choose_theme(a, cfg, folder):
    if a.theme:
        return a.theme
    if cfg.get("chu_de_tu_dong", True):
        try:
            return content.auto_theme(folder.name, cfg)
        except (Exception, SystemExit) as e:  # AI lỗi thì dùng danh sách dự phòng
            print(f"  (không tự chọn được chủ đề: {e}; dùng danh sách trong config.yaml)")
    return pick_theme(cfg, folder.name)


def cmd_content(a, cfg, folder):
    theme = choose_theme(a, cfg, folder)
    (folder / "chu_de.txt").write_text(theme, encoding="utf-8")
    items = content.generate(theme, a.count or cfg["so_anh_moi_ngay"], cfg)
    common.write_json(folder / "content.json", items)
    shutil.rmtree(folder / "art", ignore_errors=True)  # nội dung mới -> bỏ hình cũ để không bị lệch
    print(f"✓ Đã lưu {len(items)} nội dung vào {folder / 'content.json'}")
    for it in items:
        flag = " ⚠️ " + it["pinyin_warning"] if it["pinyin_warning"] else ""
        print(f"  #{it['id']} {it['idiom']} ({it['pinyin']}) – {it['meaning_vi']} | {it['punchline_vi']}{flag}")


def load_items(folder):
    p = folder / "content.json"
    if not p.exists():
        raise SystemExit(f"Chưa có {p}. Chạy 'python run.py content' trước.")
    items = common.read_json(p)
    for it in items:  # người duyệt có thể đã sửa chữ Hán -> tính lại pinyin
        if not it.get("pinyin_list") or len(it["pinyin_list"]) != len(content.han_only(it["idiom"])):
            content.add_pinyin(it)
    return items


def cmd_images(a, cfg, folder, only=None):
    items = load_items(folder)
    settings = common.day_settings(cfg, folder)
    art_dir = folder / "art"
    art_dir.mkdir(exist_ok=True)
    print(f"• Phong cách hôm nay: {settings['style_name']}")
    for it in items:
        if only and it["id"] not in only:
            continue
        if not only and (art_dir / f"{it['id']:02d}.png").exists():
            continue  # đã vẽ rồi
        print(f"  vẽ #{it['id']} {it['idiom']}…")
        images.draw(it, settings, cfg, art_dir)
        common.write_json(folder / "content.json", items)
    print("✓ Vẽ xong")


def cmd_compose(a, cfg, folder):
    items = load_items(folder)
    settings = common.day_settings(cfg, folder)
    code = cfg["cta"]["chu_trong_khung"]  # chữ "CODE" cố định; nhân viên tự ghép mã thật vào ảnh để trống
    final = folder / "final"
    shutil.rmtree(final, ignore_errors=True)
    final.mkdir()
    names = []
    for it in items:
        art = folder / "art" / f"{it['id']:02d}.png"
        im = compose.compose_item(it, art if art.exists() else None, settings, cfg)
        name = f"{it['id']:02d}_{it['idiom']}.png"
        im.save(final / name)
        names.append(name)
    n = len(items)
    compose.compose_cta(settings, cfg, code).save(final / f"{n + 1:02d}_CTA_co_ma.png")
    compose.compose_cta(settings, cfg, None).save(final / f"{n + 2:02d}_CTA_khong_ma.png")
    names += [f"{n + 1:02d}_CTA_co_ma.png", f"{n + 2:02d}_CTA_khong_ma.png"]

    theme_file = folder / "chu_de.txt"
    theme = theme_file.read_text(encoding="utf-8") if theme_file.exists() else ""
    msg = preview.chat_message(theme, cfg)
    (folder / "tin_nhan.txt").write_text(msg, encoding="utf-8")  # send_chat.py gửi đúng nội dung này
    cap = msg + "\n---------- Giải thích từng thành ngữ ----------\n\n" + preview.captions(items, cfg)
    (folder / "caption.txt").write_text(cap, encoding="utf-8")
    preview.build(folder, items, names, settings, cap)
    zip_path = shutil.make_archive(str(folder / f"bo_anh_{folder.name}"), "zip", final)
    if not settings.get("remembered"):
        content.remember(items)
        if theme:
            content.remember_theme(theme)
        settings["remembered"] = True
        common.write_json(folder / "settings.json", settings)
    print(f"✓ Xong {len(names)} ảnh: {final}\n  Xem trước: {folder / 'xem_truoc.html'}\n  File nén: {zip_path}")


# ------------------------------------------------------------------ lịch content (Hanzii)
def skip(date, reason):
    """Ghi lý do không làm bộ ảnh hôm đó (send_chat.py đọc file này để không báo lỗi)."""
    d = common.OUT / "bo_qua"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{date}.txt").write_text(reason, encoding="utf-8")
    print(f"• Bỏ qua ngày {date}: {reason}")


def screenshots(date):
    d = common.ROOT / "assets" / "tinh_nang" / date
    return sorted(p for p in d.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")) if d.exists() else []


def cmd_lich(a, cfg, date, row, shots):
    folder = common.OUT / f"CN-{date.replace('-', '')}_HANZII"
    folder.mkdir(parents=True, exist_ok=True)
    n = lich.slide_count(row)
    cj = folder / "content.json"
    print(f"• Lịch {date}: {row['pillar']} / {row['angle']} – {row['topic']} ({n} slide)")
    if a.ghep and cj.exists():
        data = carousel.clean(common.read_json(cj))
    else:
        data = carousel.write(row, n, len(shots), cfg)
        data["cta"] = lich.app_cta(row)
        data["row"] = row
        common.write_json(cj, data)
        shutil.rmtree(folder / "art", ignore_errors=True)
    for i, sl in enumerate(data["slides"], 1):
        print(f"  S{i:02d} {sl.get('tieu_de', '')} | {sl.get('chu_han', '')} {sl.get('pinyin', '')}")
    settings = common.day_settings(cfg, folder)
    art = None
    if not shots:
        try:
            art = carousel.draw_background(data, row, folder, cfg)
            common.write_json(cj, data)
        except (Exception, SystemExit) as e:
            print(f"  ⚠️ không vẽ được ảnh nền ({e}); làm bộ không có ảnh minh họa")
    for old in folder.glob("S*.png"):
        old.unlink()
    names = carousel.render(data, row, settings, cfg, folder, art, shots)

    topic = row["topic"]
    msg = preview.chat_message(topic, cfg)
    (folder / "tin_nhan.txt").write_text(msg, encoding="utf-8")
    cap = (data.get("caption", "").strip() + "\n\n" + (f"👉 {data['cta']}\n" if data.get("cta") else "")
           + "🎁 Nhập mã [MÃ_AFF] khi nâng cấp Hanzii.\n\n#hoctiengtrung #tiengtrung #hanzii\n")
    (folder / "caption.txt").write_text(cap, encoding="utf-8")
    warns = carousel.qc(data, n, row)
    if data.get("check_ok") is False and data.get("check_note"):
        warns.append("AI soát lỗi đã sửa: " + data["check_note"])
    qc_text = "[HANZII] " + ("PASS" if not warns else "NEED REVIEW") + "\n" + "".join(f"- {w}\n" for w in warns)
    (folder / "qc.txt").write_text(qc_text, encoding="utf-8")
    cards = "".join(f'<div class=c><img src="{nm}"><b>{nm}</b></div>' for nm in names)
    (folder / "xem_truoc.html").write_text(
        f"""<!doctype html><meta charset=utf-8><title>{folder.name}</title>
<style>body{{font-family:system-ui;background:#eef2f8;margin:24px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}}
.c{{background:#fff;border-radius:10px;overflow:hidden;padding-bottom:6px;text-align:center}}.c img{{width:100%;display:block}}
pre{{background:#fff;padding:12px;border-radius:8px;white-space:pre-wrap}}</style>
<h1>{folder.name} – {html.escape(topic)}</h1><pre>{html.escape(qc_text)}</pre><div class=g>{cards}</div>
<h2>Tin nhắn nhóm</h2><pre>{html.escape(msg)}</pre><h2>Caption</h2><pre>{html.escape(cap)}</pre>""", encoding="utf-8")
    zp = folder / f"{folder.name}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for nm in names + ["caption.txt", "tin_nhan.txt"]:
            z.write(folder / nm, nm)
    print(f"✓ Xong {len(names)} ảnh: {folder}\n  QC: {qc_text.strip()}\n  File nén: {zp}")


def run_calendar(a, cfg):
    """Trả về True nếu ngày này đã được xử lý theo lịch (làm bộ hoặc bỏ qua); False = làm bộ thành ngữ như cũ."""
    try:
        date = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
    except ValueError:
        return False  # thư mục thử nghiệm kiểu --date thu_A
    ds = date.isoformat()
    if date.weekday() >= 5 and not cfg["lich"].get("lam_cuoi_tuan", False):
        skip(ds, "cuối tuần (lịch content chỉ làm Thứ 2 – Thứ 6)")
        return True
    if not cfg["lich"].get("bat", True):
        return False
    if not lich.sheet_id(cfg):
        print("• Chưa cài lịch content (LICH_SHEET_ID trong .env); làm bộ thành ngữ")
        return False
    rows, src = lich.fetch(cfg)
    row = lich.find(rows, ds)
    if not row:
        print(f"• Lịch content không có dòng ngày {ds} (đọc từ {src}); làm bộ thành ngữ như cũ")
        return False
    need = cfg["lich"].get("chi_lam_khi_trang_thai") or []
    if need and row["trang_thai"] not in need:
        skip(ds, f"brief đang ở trạng thái '{row['trang_thai']}', chưa tới bước gen")
        return True
    shots = screenshots(ds)
    if row["pillar"].lower().startswith("tính năng") and not shots:
        skip(ds, f"bài tính năng app cần ảnh chụp màn hình Hanzii thật; chưa có ảnh trong assets/tinh_nang/{ds}/")
        return True
    cmd_lich(a, cfg, ds, row, shots)
    return True


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows: in được tiếng Việt cả khi ghi ra file log
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    common.load_env()
    cfg = common.load_config()
    p = argparse.ArgumentParser(description="Dây chuyền ảnh thành ngữ tiếng Trung")
    p.add_argument("cmd", choices=["all", "lich", "content", "images", "compose", "redo"])
    p.add_argument("ids", nargs="*", type=int, help="với redo: số thứ tự ảnh cần vẽ lại")
    p.add_argument("--theme", help="chủ đề hôm nay (bỏ trống = AI tự chọn chủ đề mới)")
    p.add_argument("--count", type=int, help="số ảnh nội dung")
    p.add_argument("--date", help="làm cho ngày khác, dạng 2026-12-18")
    p.add_argument("--ghep", action="store_true", help="với lich: chỉ ghép lại ảnh từ content.json đã có (sau khi sửa chữ)")
    a = p.parse_args()
    if a.cmd in ("all", "lich"):
        if run_calendar(a, cfg):
            return
        if a.cmd == "lich":
            raise SystemExit("Ngày này không có trong lịch content.")
    folder = common.day_dir(a.date)

    if a.cmd in ("all", "content"):
        cmd_content(a, cfg, folder)
    if a.cmd in ("all", "images"):
        cmd_images(a, cfg, folder)
    if a.cmd == "redo":
        if not a.ids:
            raise SystemExit("Ghi số ảnh cần vẽ lại, vd: python run.py redo 2 4")
        cmd_images(a, cfg, folder, only=set(a.ids))
    if a.cmd in ("all", "compose", "redo"):
        cmd_compose(a, cfg, folder)


if __name__ == "__main__":
    main()
