"""Bước 4: trang xem trước để duyệt cả bộ + file caption."""
import html

CAPTION = """{idiom} ({pinyin})
👉 Nghĩa: {meaning_vi}
💡 {explain_vi}
😆 "{punchline_vi}"
"""


def chat_message(theme, cfg):
    """Tin nhắn gửi nhóm đối tác theo mẫu của công ty (sửa mẫu ở config.yaml, mục tin_nhan)."""
    theme = theme.strip() or "thành ngữ mỗi ngày"
    return cfg["tin_nhan"].replace("{CHU_DE}", theme.upper()).replace("{chu_de}", theme).strip() + "\n"


def captions(items, cfg):
    parts = [CAPTION.format(**{k: it.get(k, "") for k in ("idiom", "pinyin", "meaning_vi", "explain_vi", "punchline_vi")})
             for it in items]
    tail = "\n🎁 Giảm 50% khi nâng cấp Hanzii!"
    return "\n".join(parts) + tail + "\n#hoctiengtrung #thanhngutiengtrung #hanzii\n"


def build(folder, items, finals, settings, caption_text):
    cards = []
    for it, f in zip(items, finals):
        warn = []
        if it.get("pinyin_warning"):
            warn.append("⚠️ Pinyin: " + it["pinyin_warning"])
        if it.get("check_ok") is False and it.get("check_note"):
            warn.append("🛠 AI soát lỗi đã sửa: " + it["check_note"])
        art = it.get("art", {})
        cards.append(f"""
<div class=card><img src="final/{f}">
<div class=meta><b>#{it['id']} {html.escape(it['idiom'])}</b> <i>{html.escape(it['pinyin'])}</i><br>
Nghĩa: {html.escape(it['meaning_vi'])}<br>Câu chốt: <b>{html.escape(it['punchline_vi'])}</b><br>
<small>{html.escape(it.get('explain_vi', ''))}</small>
{''.join(f'<div class=warn>{html.escape(w)}</div>' for w in warn)}
<div class=cmd>Vẽ lại hình: <code>python run.py redo {it['id']}</code><br>
<small>vẽ bởi {art.get('provider', '–')}, seed {art.get('seed', '–')}</small></div></div></div>""")
    for f in finals[len(items):]:
        cards.append(f'<div class=card><img src="final/{f}"><div class=meta><b>{f}</b></div></div>')
    page = f"""<!doctype html><meta charset=utf-8><title>Duyệt bộ ảnh {folder.name}</title>
<style>body{{font-family:system-ui,sans-serif;background:#f4f1ea;margin:24px;color:#222}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}
.card{{background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 2px 8px #0002}}
.card img{{width:100%;display:block}}.meta{{padding:10px 12px;font-size:14px;line-height:1.5}}
.warn{{background:#fff3cd;padding:4px 8px;border-radius:6px;margin-top:6px}}
.cmd{{margin-top:6px;color:#555}}pre{{background:#fff;padding:12px;border-radius:8px;white-space:pre-wrap}}</style>
<h1>Bộ ảnh ngày {folder.name}</h1>
<p>Phong cách: <b>{settings['style_name']}</b>. Muốn sửa chữ: mở <code>content.json</code>, sửa, rồi chạy <code>python run.py compose</code>.</p>
<div class=grid>{''.join(cards)}</div>
<h2>Caption gợi ý</h2><pre>{html.escape(caption_text)}</pre>"""
    (folder / "xem_truoc.html").write_text(page, encoding="utf-8")
