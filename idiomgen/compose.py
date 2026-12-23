"""Bước 3: ghép chữ + hình theo template cố định (chữ do code vẽ nên luôn đúng dấu, đúng chữ Hán)."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .common import FONTS, ROOT

# Tối đa 2 họ font (Be Vietnam Pro + Baloo 2 cho pinyin) và font bút lông cho chữ Hán
F_HAN = FONTS / "MaShanZheng.ttf"                   # chữ Hán kiểu bút lông
F_PINYIN = FONTS / "Baloo2.ttf"                     # chỉ dùng cho pinyin: Be Vietnam Pro thiếu ǎ ǐ ǒ ǔ ǚ ǘ ǜ
F_BOLD = FONTS / "BeVietnamPro-ExtraBold.ttf"       # tiêu đề: câu chốt, chữ trên ảnh CTA
F_BODY = FONTS / "BeVietnamPro-SemiBoldItalic.ttf"  # nghĩa tiếng Việt

WHITE = (255, 255, 255, 255)


_CMAP = {}


def _han_cmap():
    if not _CMAP:
        from fontTools.ttLib import TTFont
        _CMAP.update({chr(c): 1 for c in TTFont(str(F_HAN)).getBestCmap()})
    return _CMAP


def hexc(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


# ------------------------------------------------------------------ nền
def background(W, H, pal, cfg):
    custom = cfg["bo_cuc"].get("anh_nen")
    if custom:
        return Image.open(ROOT / custom).convert("RGBA").resize((W, H), Image.LANCZOS)
    top, bot = hexc(pal["tren"]), hexc(pal["duoi"])
    t = np.linspace(0, 1, H)[:, None]
    arr = (np.array(top[:3]) * (1 - t[..., None]) + np.array(bot[:3]) * t[..., None])
    arr = np.repeat(arr, W, axis=1).astype("uint8")
    im = Image.fromarray(arr, "RGB").convert("RGBA")
    # họa tiết lượn sóng rất mờ, cùng tông với nền
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    line = hexc(pal["hoa_tiet"])[:3] + (70,)
    step = max(40, W // 22)
    for y0 in range(-step, H + step, step):
        pts = [(x, y0 + 10 * math.sin(x / 37 + y0)) for x in range(0, W + 20, 20)]
        d.line(pts, fill=line, width=2)
    return Image.alpha_composite(im, over)


def card(img, x, y, w, h, fill, border=None, r=32, bw=3):
    """Thẻ chữ nhật bo góc (vẽ ở cỡ gấp đôi rồi thu nhỏ cho mịn)."""
    ss = 2
    c = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    ImageDraw.Draw(c).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=fill,
                                        outline=border, width=bw * ss if border else 0)
    img.alpha_composite(c.resize((w, h), Image.LANCZOS), (x, y))


# ------------------------------------------------------------------ hình nhân vật
def cutout(art: Image.Image):
    """Tách nền trắng bằng cách loang từ mép ảnh. Trả về (ảnh RGBA, tách_được?)."""
    rgb = art.convert("RGB")
    a = np.asarray(rgb).astype(int)
    near_white = (a.min(axis=2) > 225) & (a.max(axis=2) - a.min(axis=2) < 25)
    lab = Image.fromarray(np.where(near_white, 0, 255).astype("uint8")).copy()  # copy: để floodfill ghi được
    W, H = lab.size
    for x in range(0, W, 8):
        for y in (0, H - 1):
            if lab.getpixel((x, y)) == 0:
                ImageDraw.floodfill(lab, (x, y), 128)
    for y in range(0, H, 8):
        for x in (0, W - 1):
            if lab.getpixel((x, y)) == 0:
                ImageDraw.floodfill(lab, (x, y), 128)
    bgmask = np.asarray(lab) == 128
    removed = bgmask.mean()
    if removed < 0.10:
        return None, False
    alpha = Image.fromarray(np.where(bgmask, 0, 255).astype("uint8"))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    bbox = alpha.getbbox()
    return out.crop(bbox), True


def sticker(im: Image.Image, border):
    """Viền trắng quanh nhân vật."""
    pad = border * 2
    canvas = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    a = Image.new("L", canvas.size, 0)
    a.paste(im.getchannel("A"), (pad, pad))
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    white.putalpha(a.filter(ImageFilter.MaxFilter(border * 2 + 1)).filter(ImageFilter.GaussianBlur(1.2)))
    canvas.alpha_composite(white)
    canvas.alpha_composite(im, (pad, pad))
    return canvas


def art_panel(art_path, w, h, fill, k):
    """Khung minh họa bo góc: nhân vật đứng sát đáy khung, không tràn ra lề ảnh."""
    panel = Image.new("RGBA", (w, h), fill)
    if art_path and art_path.exists():
        art = Image.open(art_path)
        cut, ok = cutout(art)
        if ok:
            st = sticker(cut, max(4, int(6 * k)))
            s = min(w * 0.98 / st.width, h * 0.95 / st.height)
            st = st.resize((int(st.width * s), int(st.height * s)), Image.LANCZOS)
            hide = int(14 * k)  # giấu viền trắng ở chân nhân vật
            panel.alpha_composite(st.crop((0, 0, st.width, st.height - hide)), ((w - st.width) // 2, h - st.height + hide))
        else:  # ảnh không có nền trắng: phủ kín khung
            art = art.convert("RGBA")
            s = max(w / art.width, h / art.height)
            art = art.resize((math.ceil(art.width * s), math.ceil(art.height * s)), Image.LANCZOS)
            x = (art.width - w) // 2
            panel.alpha_composite(art.crop((x, 0, x + w, h)))
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], int(64 * k), fill=255)
    panel.putalpha(m.resize((w, h), Image.LANCZOS))
    return panel


# ------------------------------------------------------------------ chữ
def text_w(d, txt, f, stroke=0):
    b = d.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    return b[2] - b[0], b[3] - b[1], b


def draw_center(d, cx, y, txt, f, fill, stroke=0, stroke_fill=None, shadow=None):
    w, h, b = text_w(d, txt, f)  # canh theo khung chữ không viền để các lớp viền chồng khít nhau
    x = cx - w / 2 - b[0]
    if shadow:
        d.text((x + shadow[0], y + shadow[1] - b[1]), txt, font=f, fill=shadow[2], stroke_width=stroke, stroke_fill=shadow[2])
    d.text((x, y - b[1]), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return h


def draw_block(d, cx, cy, lines, f, lh, fill):
    """Vẽ các dòng chữ canh giữa quanh điểm (cx, cy), cùng đường chân chữ nên dấu không làm lệch dòng."""
    cap = text_w(d, "H", f)[1]
    y = cy - (len(lines) - 1) * lh / 2 + cap / 2
    for ln in lines:
        d.text((cx, y), ln, font=f, fill=fill, anchor="ms")
        y += lh


def fit_lines(d, text, path, max_w, max_h, start, minimum, max_lines=2, weight=None, split_comma=False):
    """Tìm cỡ chữ lớn nhất để câu vừa khung, tự xuống dòng (ưu tiên ngắt ở dấu phẩy).
    split_comma=True: luôn ngắt đúng ở dấu phẩy (câu chốt 2 vế)."""
    text = text.strip()
    if split_comma and text.count(",") == 1 and not text.endswith(","):
        a, b = (t.strip() for t in text.split(","))
        for size in range(start, minimum - 1, -2):
            f = font(path, size, weight)
            if max(text_w(d, a + ",", f)[0], text_w(d, b, f)[0]) <= max_w and size * 1.3 * 2 <= max_h:
                return f, [a + ",", b], size * 1.3
    if "," in text and max_lines >= 2:
        a, b = text.split(",", 1)
        candidates = [[a.strip() + ",", b.strip()]]
    else:
        candidates = []
    words = text.split()
    splits = [[" ".join(words[:k]), " ".join(words[k:])] for k in range(1, len(words))]
    splits.sort(key=lambda ln: abs(len(ln[0]) - len(ln[1])))  # ưu tiên 2 dòng dài bằng nhau
    candidates += splits
    candidates.insert(0, [text])
    # lượt 1: cố giữ 1 dòng (chỉ thu nhỏ tối đa ~20%)
    size = start
    while size >= start * 0.8:
        f = font(path, size, weight)
        w, h, _ = text_w(d, text, f)
        if w <= max_w and size * 1.3 <= max_h:
            return f, [text], size * 1.3
        size -= 2
    size = start
    while size >= minimum:
        f = font(path, size, weight)
        for lines in candidates:
            if len(lines) > max_lines:
                continue
            ws = [text_w(d, ln, f)[0] for ln in lines]
            lh = size * 1.3
            if max(ws) <= max_w and lh * len(lines) <= max_h:
                return f, lines, lh
        size -= 2
    f = font(path, minimum, weight)
    return f, candidates[-1] if len(candidates) > 1 else [text], minimum * 1.3


# ------------------------------------------------------------------ ảnh nội dung
def compose_item(item, art_path, settings, cfg):
    """Cột chữ Hán bên trái, nghĩa + nhân vật bên phải, câu chốt là khung ngang ở dưới."""
    W, H = cfg["bo_cuc"]["rong"], cfg["bo_cuc"]["cao"]
    k = W / 1080
    pal = settings["palette"]
    han_col = hexc(pal["chu_han"])
    M = int(W * cfg["bo_cuc"].get("le_an_toan", 0.065))  # lề an toàn
    gap = int(24 * k)
    img = background(W, H, pal, cfg)

    box_h = int(230 * k)
    box_y = H - M - box_h
    col_w, col_h = int(290 * k), box_y - gap - M
    rx, rw = M + col_w + gap, W - 2 * M - col_w - gap
    mean_h = int(210 * k)

    the, vien = hexc(pal["the"]), hexc(pal["vien_the"])
    card(img, M, M, col_w, col_h, the, vien)
    card(img, rx, M, rw, mean_h, the, vien)
    img.alpha_composite(art_panel(art_path, rw, col_h - mean_h - gap, hexc(pal["khung_hinh"]), k), (rx, M + mean_h + gap))
    card(img, M, box_y, W - 2 * M, box_h, hexc(pal["hop"]))
    d = ImageDraw.Draw(img)

    # ---- nghĩa tiếng Việt
    f, lines, lh = fit_lines(d, item["meaning_vi"], F_BODY, rw - 60 * k, mean_h - 30 * k, int(58 * k), int(30 * k))
    draw_block(d, rx + rw / 2, M + mean_h / 2, lines, f, lh, hexc(pal["nghia"]))

    # ---- câu chốt (mỗi vế 1 dòng)
    text = item["punchline_vi"].upper() if cfg["bo_cuc"].get("viet_hoa_cau_chot", True) else item["punchline_vi"]
    f, lines, lh = fit_lines(d, text, F_BOLD, W - 2 * M - 70 * k, box_h - 30 * k, int(76 * k), int(34 * k), split_comma=True)
    draw_block(d, W / 2, box_y + box_h / 2, lines, f, lh, WHITE)

    # ---- cột pinyin + chữ Hán
    chars = list(item["idiom"])
    missing = [ch for ch in chars if ch not in _han_cmap()]
    if missing:
        print(f"    ⚠️ Font bút lông thiếu chữ {''.join(missing)} – đổi F_HAN sang font khác nếu ảnh lỗi ô vuông")
    pys = item.get("pinyin_list") or item["pinyin"].split()
    n = len(chars)
    pad = 26 * k
    cell = min(300 * k, (col_h - 2 * pad) / n)
    py_size = int(min(54 * k, cell * 0.22))
    py_h = py_size * 1.3  # đủ chỗ cho dấu thanh ở trên và đuôi g, q, p ở dưới
    han_size = int(min(cell - py_h - 8 * k, col_w - 50 * k))
    fh, fp = font(F_HAN, han_size), font(F_PINYIN, py_size, weight=700)
    y = M + (col_h - cell * n) / 2
    cx = M + col_w / 2
    for ch, py in zip(chars, pys + [""] * n):
        d.text((cx, y + py_h * 0.76), py, font=fp, fill=hexc(pal["nghia"]), anchor="ms")
        h = text_w(d, ch, fh)[1]
        draw_center(d, cx, y + py_h + (cell - py_h - h) / 2, ch, fh, han_col,
                    stroke=max(1, int(han_size * 0.012)), stroke_fill=han_col)
        y += cell
    return img.convert("RGB")


# ------------------------------------------------------------------ 2 ảnh CTA
def compose_cta(settings, cfg, code: str | None):
    """Logo -> ưu đãi -> ô CODE lớn -> hướng dẫn nhập mã. code=None: để trống ô cho nhân viên ghép mã."""
    W, H = cfg["bo_cuc"]["rong"], cfg["bo_cuc"]["cao"]
    k = W / 1080
    pal = settings["palette"]
    c = cfg["cta"]
    M = int(W * cfg["bo_cuc"].get("le_an_toan", 0.065))
    iw = W - 2 * M
    img = background(W, H, pal, cfg)

    # logo trên thẻ trắng
    logo = Image.open(ROOT / c["logo"]).convert("RGBA")
    logo = logo.crop(logo.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
    lw = int(600 * k)
    logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    cw, ch = lw + int(110 * k), logo.height + int(64 * k)
    ly = int(100 * k)
    card(img, (W - cw) // 2, ly, cw, ch, WHITE, hexc(pal["vien_the"]), r=int(48 * k))
    img.alpha_composite(logo, ((W - lw) // 2, ly + (ch - logo.height) // 2))

    box_h, box_y = int(460 * k), int(610 * k)
    d = ImageDraw.Draw(img)
    f, lines, lh = fit_lines(d, c["uu_dai"], F_BOLD, iw, 150 * k, int(88 * k), int(50 * k), max_lines=1)
    draw_block(d, W / 2, (ly + ch + box_y) / 2, lines, f, lh, hexc(pal["chu_cta"]))

    card(img, M, box_y, iw, box_h, hexc(pal["hop"]), WHITE, r=int(48 * k), bw=int(10 * k))
    d = ImageDraw.Draw(img)
    if code:
        f, lines, lh = fit_lines(d, code, F_BOLD, iw * 0.8, box_h * 0.8, int(230 * k), int(60 * k), max_lines=1)
        draw_block(d, W / 2, box_y + box_h / 2, lines, f, lh, WHITE)

    text = c["huong_dan"] if code else c["huong_dan_o_trong"]
    f, lines, lh = fit_lines(d, text, F_BODY, iw, 160 * k, int(52 * k), int(32 * k))
    draw_block(d, W / 2, (box_y + box_h + H - M) / 2, lines, f, lh, hexc(pal["chu_cta"]))
    return img.convert("RGB")
