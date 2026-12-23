"""Bộ carousel theo lịch content: AI viết chữ từng slide, vẽ 1 ảnh nền không chữ, code chèn chữ.
Chữ luôn do code vẽ bằng font nên đúng dấu tiếng Việt, đúng pinyin, đúng chữ Hán."""
import json
import random
import re

from PIL import Image, ImageDraw
from pypinyin import Style, pinyin

from . import compose, content, images
from .common import FONTS, ROOT
from .compose import WHITE, card, font, hexc

F_HEAD = FONTS / "BeVietnamPro-ExtraBold.ttf"        # tiêu đề
F_EM = FONTS / "BeVietnamPro-SemiBoldItalic.ttf"     # nghĩa / câu dịch
F_BODY = FONTS / "Baloo2.ttf"                        # nội dung + pinyin (có đủ dấu thanh)
F_BRUSH = FONTS / "MaShanZheng.ttf"                  # chữ Hán chính, kiểu bút lông
F_ZH = FONTS / "NotoSansSC.ttf"                      # chữ Hán trong câu ví dụ, danh sách

CJK = re.compile(r"[\u2e80-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")
CJK_PUNCT = "，。？！：；、）》」』…"


# ================================================================== nội dung
def _prompt(name, **kw):
    return (ROOT / "prompts" / name).read_text(encoding="utf-8").format(**kw)


def write(row, n, shots, cfg):
    """Gọi Gemini viết chữ cho n slide rồi tự soát lỗi. shots = số ảnh chụp app có sẵn."""
    from .lich import app_links
    asset = ""
    if shots:
        asset = (f"- Có {shots} ảnh chụp màn hình THẬT của app (đánh số 1..{shots}). Gắn \"anh_app\" cho các slide cần "
                 "giao diện; chỉ mô tả những gì người dùng thấy trên ảnh, không bịa thao tác.\n")
    kw = dict(pillar=row["pillar"], angle=row["angle"], topic=row["topic"], doi_tuong=row["doi_tuong"],
              idea=row["idea"], direction=row["direction"], mood=row["mood"], n=n,
              links=app_links(row) or "(không có)", asset_note=asset)
    data = content._gemini(_prompt("lich_viet_slide.txt", **kw), cfg, keep_dict=True)
    if cfg["gemini"].get("tu_kiem_tra", True):
        try:
            checked = content._gemini(_prompt("lich_kiem_tra.txt", topic=row["topic"], idea=row["idea"],
                                              direction=row["direction"], n=n,
                                              content=json.dumps(data, ensure_ascii=False, indent=1)),
                                      cfg, keep_dict=True)
            if isinstance(checked, dict) and len(checked.get("slides", [])) == len(data.get("slides", [])):
                data = checked
        except (Exception, SystemExit) as e:
            print(f"  (bỏ qua bước soát lỗi: {e})")
    slides = data.get("slides", [])[:n]
    if slides:
        slides[0]["tieu_de"] = row["topic"]  # slide 1 luôn lấy đúng Topic trong lịch
    data["slides"] = slides
    return clean(data)


def clean(data):
    """AI đôi khi trả null: đổi thành chuỗi/danh sách rỗng để khâu vẽ không lỗi."""
    for sl in data.get("slides", []):
        for k in ("tieu_de", "phu_de", "chu_han", "pinyin", "nghia", "ghi_chu"):
            sl[k] = str(sl.get(k) or "").strip()
        for k in ("vi_du", "y_chinh"):
            sl[k] = [{kk: re.sub(r"^\s*\d+\s*[.)]\s*", "", str(v.get(kk) or "")).strip() for kk in ("zh", "pinyin", "vi")}
                     for v in (sl.get(k) or []) if isinstance(v, dict)]
    return data


def _syll(s):
    s = re.sub(r"[^a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüê\s]", " ", s.lower().replace("·", " "))
    return s.split()


def qc(data, n, row):
    """Tự kiểm tra: số slide, pinyin so với thư viện pypinyin. Trả về danh sách cảnh báo."""
    clean(data)
    warn = []
    if len(data["slides"]) != n:
        warn.append(f"có {len(data['slides'])} slide, lịch yêu cầu {n}")
    pairs = []
    for i, s in enumerate(data["slides"], 1):
        pairs.append((i, s.get("chu_han", ""), s.get("pinyin", "")))
        for v in (s.get("vi_du") or []) + (s.get("y_chinh") or []):
            pairs.append((i, v.get("zh", ""), v.get("pinyin", "")))
    for i, zh, py in pairs:
        han = "".join(CJK.findall(zh))
        han = "".join(ch for ch in han if "\u4e00" <= ch <= "\u9fff")
        if not han or re.search(r"[0-9A-Za-z]", zh):  # có số/chữ Latin: bỏ qua so sánh
            continue
        if not py:
            warn.append(f"S{i:02d} '{zh}' thiếu pinyin")
            continue
        ref = [p[0] for p in pinyin(han, style=Style.TONE)]
        got = _syll(py)
        if [g.replace("ü", "u") for g in got] != [r.replace("ü", "u") for r in ref]:
            warn.append(f"S{i:02d} pinyin '{py}' khác thư viện '{' '.join(ref)}' (chữ đa âm? kiểm tra)")
    if row.get("trang_thai") and row["trang_thai"] not in ("Sẵn sàng gen", "Cần sửa"):
        warn.append(f"brief đang ở trạng thái '{row['trang_thai']}' (chưa duyệt)")
    return warn


def draw_background(data, row, folder, cfg):
    """1 ảnh minh họa không chữ cho cả bộ, theo mood của lịch."""
    art = folder / "art"
    art.mkdir(exist_ok=True)
    if (art / "01.png").exists():
        return art / "01.png"
    scene = data.get("anh_nen_en") or f"illustration for: {row['mood']}"
    item = {"id": 1, "scene_en": scene}
    settings = {"style": "clean modern editorial illustration, soft natural light, airy composition, "
                         "calm negative space, high quality"}
    cfg2 = {**cfg, "ve_anh": {**cfg["ve_anh"], "hau_to_prompt": cfg["lich"]["hau_to_anh_nen"]}}
    for attempt in range(cfg["lich"].get("so_lan_ve_lai", 3)):
        images.draw(item, settings, cfg2, art, seed=random.randint(1, 2_000_000_000))
        found = has_text(art / "01.png", cfg)
        if not found:
            data["art"] = item.get("art")
            return art / "01.png"
        print(f"    ảnh nền có chữ ({found}), vẽ lại…")
    (art / "01.png").unlink()
    print("    ⚠️ vẽ mãi vẫn có chữ: bộ này không dùng ảnh minh họa")
    return None


def has_text(path, cfg):
    """Nhờ Gemini nhìn ảnh: có chữ/ký tự giả nào không. Trả về mô tả ngắn nếu có, rỗng nếu sạch."""
    import base64
    import io
    import os
    import requests
    im = Image.open(path).convert("RGB")
    im.thumbnail((768, 768))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    body = {"contents": [{"parts": [
        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}},
        {"text": "Does this image contain ANY visible text: letters, digits, Chinese characters, pseudo-writing, "
                 "calligraphy strokes that look like characters, logos or labels? Answer JSON "
                 '{"has_text": true/false, "what": "short description"}'}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    for model in cfg["gemini"]["models"]:
        try:
            r = requests.post(content.API.format(model=model), json=body, timeout=90,
                              headers={"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")})
            if r.status_code != 200:
                continue
            ans = content._parse_json(r.json()["candidates"][0]["content"]["parts"][0]["text"], keep_dict=True)
            return (ans.get("what") or "có chữ") if ans.get("has_text") else ""
        except Exception:
            continue
    return ""  # không kiểm tra được thì vẫn dùng ảnh


# ================================================================== chữ nhiều font
class Face:
    """Một kiểu chữ: phần Latin/Việt dùng font chính, chữ Hán tự đổi sang font Trung."""

    def __init__(self, path, size, weight=None, zh_path=F_ZH, zh_weight=600):
        self.size = size
        self.lat = font(path, size, weight)
        self.zh = font(zh_path, size, zh_weight if zh_path == F_ZH else None)

    def runs(self, text):
        out = []
        for ch in text:
            z = bool(CJK.match(ch))
            if out and out[-1][0] == z:
                out[-1][1] += ch
            else:
                out.append([z, ch])
        return out

    def width(self, text):
        return sum((self.zh if z else self.lat).getlength(s) for z, s in self.runs(text))

    def draw(self, d, x, base, text, fill):
        for z, s in self.runs(text):
            f = self.zh if z else self.lat
            d.text((x, base), s, font=f, fill=fill, anchor="ls")
            x += f.getlength(s)


def wrap(face, text, max_w):
    if CJK.search(text) and face.width(text) > max_w:  # câu Trung dài: ưu tiên xuống dòng ở dấu phẩy
        parts = [p for p in re.split(r"(?<=[，；：])", text.strip()) if p]
        if len(parts) > 1 and all(face.width(p) <= max_w for p in parts):
            return parts
    return _wrap(face, text, max_w)


def _wrap(face, text, max_w):
    toks = re.findall(rf"[{CJK_PUNCT}]+|{CJK.pattern}[{CJK_PUNCT}]*|[^\s\u2e80-\u9fff\uff00-\uffef]+|\s+", text.strip())
    lines, cur = [], ""
    for t in toks:
        if t.isspace():
            if cur:
                cur += " "
            continue
        joined = cur + t
        if cur and face.width(joined.rstrip()) > max_w and t[0] not in CJK_PUNCT:
            lines.append(cur.rstrip())
            cur = t
        else:
            cur = joined
    if cur.strip():
        lines.append(cur.rstrip())
    return lines or [""]


class Text:
    """Khối chữ đã ngắt dòng, đo được chiều cao, vẽ canh giữa hoặc canh trái."""

    def __init__(self, face, text, max_w, fill, align="center", lh=1.32, max_lines=None, balance=False):
        self.face, self.fill, self.align = face, fill, align
        self.lines = wrap(face, text, max_w)
        if balance and len(self.lines) > 1:  # chia dòng đều nhau, tránh 1 chữ lẻ ở dòng cuối
            w = max_w
            while w > max_w * 0.5:
                cand = wrap(face, text, w * 0.95)
                if len(cand) != len(self.lines):
                    break
                self.lines, w = cand, w * 0.95
        self.lh = face.size * lh
        self.ok = max_lines is None or len(self.lines) <= max_lines
        self.h = self.lh * len(self.lines)
        self.w = max(face.width(ln) for ln in self.lines)

    def draw(self, d, x, y, w):
        base = y + self.lh * 0.5 + self.face.size * 0.36
        for ln in self.lines:
            lw = self.face.width(ln)
            lx = x + (w - lw) / 2 if self.align == "center" else x
            self.face.draw(d, lx, base, ln, self.fill)
            base += self.lh


class Inline:
    """Chữ Hán + pinyin trên cùng một dòng (cùng đường chân chữ)."""

    def __init__(self, a, b, gap):
        self.a, self.b, self.gap = a, b, gap
        self.h, self.lines = a.h, a.lines

    def draw(self, d, x, y, w):
        base = y + self.a.lh * 0.5 + self.a.face.size * 0.36
        self.a.face.draw(d, x, base, self.a.lines[0], self.a.fill)
        self.b.face.draw(d, x + self.a.w + self.gap, base, self.b.lines[0], self.b.fill)


# ================================================================== bố cục slide
class Kit:
    def __init__(self, cfg, settings, W, H):
        self.cfg, self.W, self.H = cfg, W, H
        self.k = W / 1440
        self.pal = settings["palette"]
        self.M = int(W * cfg["bo_cuc"].get("le_an_toan", 0.065))
        self.blue = hexc(self.pal["chu_han"])
        self.red = hexc(self.pal["hop"])
        self.dark = hexc(self.pal["nghia"])
        self.grey = (95, 99, 110, 255)
        self.tint = hexc(self.pal["khung_hinh"])
        logo = Image.open(ROOT / cfg["cta"]["logo"]).convert("RGBA")
        self.logo = logo.crop(logo.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())

    def base(self):
        return compose.background(self.W, self.H, self.pal, self.cfg)

    def logo_pill(self, img, x, y, h, center=False):
        lh = int(h * 0.62)
        lg = self.logo.resize((int(self.logo.width * lh / self.logo.height), lh), Image.LANCZOS)
        w = lg.width + int(h * 0.9)
        if center:
            x = (self.W - w) // 2
        card(img, x, y, w, h, WHITE, hexc(self.pal["vien_the"]), r=h // 2, bw=max(2, int(3 * self.k)))
        img.alpha_composite(lg, (x + (w - lg.width) // 2, y + (h - lh) // 2))
        return w

    def photo(self, path, w, h, r):
        """Cắt ảnh vừa khung w×h (lấp đầy), bo góc; dải cắt đặt vào vùng có nhiều chi tiết nhất."""
        import numpy as np
        from PIL import ImageFilter
        im = Image.open(path).convert("RGBA")
        s = max(w / im.width, h / im.height)
        im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
        x, y = (im.width - w) // 2, int((im.height - h) * 0.4)
        if im.height - h > 4:
            edges = np.asarray(im.convert("L").filter(ImageFilter.FIND_EDGES), dtype=float).sum(axis=1)
            win = np.convolve(edges, np.ones(h), "valid")
            y = int(np.argmax(win))
        im = im.crop((x, y, x + w, y + h))
        return _round(im, r)

    def fit(self, path, w, h, r):
        """Co ảnh (vd ảnh chụp màn hình app) cho lọt khung, giữ nguyên tỉ lệ, không cắt."""
        im = Image.open(path).convert("RGBA")
        s = min(w / im.width, h / im.height)
        return _round(im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS), r)


def _round(im, r):
    m = Image.new("L", (im.width * 2, im.height * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], r * 2, fill=255)
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), m.resize(im.size, Image.LANCZOS)))
    return im


def _blocks(kit, s, sl, w, sc, shots):
    """Danh sách khối (chiều cao, hàm vẽ) cho phần thân slide ở tỉ lệ sc."""
    k = kit.k * sc
    out, ok = [], True

    def text(face, t, fill, max_lines=None, align="center", width=w, lh=1.32, balance=False):
        nonlocal ok
        tb = Text(face, t, width, fill, align=align, lh=lh, max_lines=max_lines, balance=balance)
        ok &= tb.ok
        return tb

    def add(h, fn, gap):
        out.append((h, fn, gap * k))

    if sl.get("tieu_de"):
        tb = text(Face(F_HEAD, int(84 * k)), sl["tieu_de"], kit.blue, max_lines=3, balance=True)
        add(tb.h, lambda d, x, y, tb=tb: tb.draw(d, x, y, w), 34)

    shot = sl.get("anh_app")
    if shot and shots and 1 <= int(shot) <= len(shots):
        ih = int(700 * k)
        im = kit.fit(shots[int(shot) - 1], w, ih, int(28 * kit.k))
        add(im.height, lambda d, x, y, im=im: d._image.alpha_composite(im, (int(x + (w - im.width) / 2), int(y))), 34)

    zh = (sl.get("chu_han") or "").strip()
    if zh:
        n_han = len(CJK.findall(zh))
        size = 260 if n_han <= 4 else (150 if n_han <= 10 else 118)
        tb = text(Face(F_BRUSH, int(size * k), zh_path=F_BRUSH), zh, kit.blue, lh=1.2)
        add(tb.h, lambda d, x, y, tb=tb: tb.draw(d, x, y, w), 14)
        if sl.get("pinyin"):
            tb = text(Face(F_BODY, int(60 * k), 600), sl["pinyin"], kit.grey)
            add(tb.h, lambda d, x, y, tb=tb: tb.draw(d, x, y, w), 22)
    if sl.get("nghia"):
        tb = text(Face(F_EM, int(64 * k)), sl["nghia"], kit.dark)
        add(tb.h, lambda d, x, y, tb=tb: tb.draw(d, x, y, w), 34)

    for ex in sl.get("vi_du") or []:
        pad = int(34 * k)
        iw = w - 2 * pad
        parts = [text(Face(F_BODY, int(62 * k), 600, zh_weight=700), ex.get("zh", ""), kit.blue, width=iw)]
        if ex.get("pinyin"):
            parts.append(text(Face(F_BODY, int(44 * k), 500), ex["pinyin"], kit.grey, width=iw))
        if ex.get("vi"):
            parts.append(text(Face(F_EM, int(50 * k)), ex["vi"], kit.dark, width=iw))
        gap = int(10 * k)
        h = sum(p.h for p in parts) + gap * (len(parts) - 1) + 2 * pad

        def draw_ex(d, x, y, parts=parts, h=h, pad=pad, gap=gap):
            card(d._image, int(x), int(y), int(w), int(h), kit.tint, r=int(28 * kit.k))
            yy = y + pad
            for p in parts:
                p.draw(d, x + pad, yy, w - 2 * pad)
                yy += p.h + gap
        add(h, draw_ex, 26)

    items = sl.get("y_chinh") or []
    if len(items) == 1 and not items[0].get("zh"):  # 1 ý duy nhất: viết thành đoạn, không đánh số
        tb = text(Face(F_BODY, int(52 * k), 500), items[0]["vi"], kit.dark, lh=1.25)
        add(tb.h, lambda d, x, y, tb=tb: tb.draw(d, x, y, w), 30)
        items = []
    for i, it in enumerate(items, 1):
        badge = int(76 * k)
        tx = badge + int(26 * k)
        tw = w - tx
        parts = []
        if it.get("zh"):
            zt = text(Face(F_BODY, int(58 * k), 600, zh_weight=700), it["zh"], kit.blue, align="left", width=tw)
            pt = text(Face(F_BODY, int(42 * k), 500), it["pinyin"], kit.grey, align="left", width=tw) if it.get("pinyin") else None
            gapx = int(24 * k)
            if pt and len(zt.lines) == 1 and len(pt.lines) == 1 and zt.w + gapx + pt.w <= tw:
                parts.append(Inline(zt, pt, gapx))  # chữ Hán và pinyin cùng 1 dòng
            else:
                parts += [zt] + ([pt] if pt else [])
        if it.get("vi"):
            parts.append(text(Face(F_BODY, int(52 * k), 500), it["vi"], kit.dark, align="left", width=tw, lh=1.25))
        if not parts:
            continue
        h = max(badge, sum(p.h for p in parts))

        def draw_item(d, x, y, parts=parts, i=i, badge=badge, tx=tx, tw=tw):
            d.ellipse([x, y, x + badge, y + badge], fill=kit.red)
            f = font(F_HEAD, int(badge * 0.5))
            d.text((x + badge / 2, y + badge / 2), str(i), font=f, fill=WHITE, anchor="mm")
            yy = y + max(0, (badge - parts[0].h) / 2) if len(parts) == 1 else y
            for p in parts:
                p.draw(d, x + tx, yy, tw)
                yy += p.h
        add(h, draw_item, 26)

    if sl.get("ghi_chu"):
        bar = int(10 * k)
        tb = text(Face(F_BODY, int(48 * k), 500), sl["ghi_chu"], kit.dark, width=w - bar - int(70 * k))
        pad = int(26 * k)
        h = tb.h + 2 * pad

        def draw_note(d, x, y, tb=tb, h=h, pad=pad, bar=bar):
            card(d._image, int(x), int(y), int(w), int(h), kit.tint, r=int(24 * kit.k))
            d.rounded_rectangle([x + int(22 * k), y + pad, x + int(22 * k) + bar, y + h - pad], bar // 2, fill=kit.red)
            tb.draw(d, x + bar + int(46 * k), y + pad, w - bar - int(70 * k))
        add(h, draw_note, 30)

    if sl.get("cta"):
        tb = text(Face(F_HEAD, int(54 * k)), sl["cta"], WHITE, width=w - int(100 * k))
        pad = int(30 * k)
        h = tb.h + 2 * pad

        def draw_cta(d, x, y, tb=tb, h=h, pad=pad):
            card(d._image, int(x), int(y), int(w), int(h), kit.red, r=int(h // 2) if tb.h < 80 * k else int(40 * kit.k))
            tb.draw(d, x + int(50 * k), y + pad, w - int(100 * k))
        add(h, draw_cta, 30)
    return out, ok


def _layout(kit, sl, w, avail, shots):
    """Tìm tỉ lệ chữ lớn nhất để mọi khối lọt khung."""
    sc = 1.3
    while True:
        blocks, ok = _blocks(kit, None, sl, w, sc, shots)
        total = sum(h for h, _, _ in blocks) + sum(g for _, _, g in blocks[:-1])
        if (total <= avail and ok) or sc <= 0.5:
            return blocks, total, sc
        sc -= 0.04


def _draw_blocks(d, blocks, x, y):
    for h, fn, gap in blocks:
        fn(d, x, y)
        y += h + gap


def slide(kit, sl, idx, n, art, shots):
    W, H, M, k = kit.W, kit.H, kit.M, kit.k
    img = kit.base()
    d = ImageDraw.Draw(img)
    navy = kit.pal["tren"] != "#ffffff"
    if idx == 1:
        bar = int(112 * k)
        kit.logo_pill(img, 0, M, bar, center=True)
        y0 = M + bar + int(40 * k)
        title_col = WHITE if navy else kit.blue
        tag = (sl.get("_tag") or "").upper()
        # khối chữ dưới ảnh: nhãn + tiêu đề + phụ đề
        w = W - 2 * M
        sc = 1.0
        while True:
            ft = Face(F_HEAD, int(98 * k * sc))
            tt = Text(ft, sl.get("tieu_de", ""), w, title_col, lh=1.22, balance=True)
            sub = Text(Face(F_BODY, int(50 * k * sc), 500), sl.get("phu_de", ""), w,
                       WHITE if navy else kit.dark) if sl.get("phu_de") else None
            th = tt.h + (sub.h + 24 * k if sub else 0)
            if (len(tt.lines) <= 3 and th <= H * 0.30) or sc < 0.55:
                break
            sc -= 0.05
        tag_h = int(74 * k) if tag else 0
        text_top = H - M - th - (tag_h + int(30 * k) if tag else 0)
        img_h = int(text_top - int(50 * k) - y0)
        if art is not None and kit.cover_is_shot:  # ảnh chụp app: giữ nguyên, không cắt
            card(img, M, y0, w, img_h, kit.tint, r=int(56 * k))
            sh = kit.fit(art, w - int(60 * k), img_h - int(60 * k), int(28 * k))
            img.alpha_composite(sh, (M + (w - sh.width) // 2, y0 + (img_h - sh.height) // 2))
        elif art is not None:
            img.alpha_composite(kit.photo(art, w, img_h, int(56 * k)), (M, y0))
        else:
            card(img, M, y0, w, img_h, kit.tint, r=int(56 * k))
        d = ImageDraw.Draw(img)
        y = text_top
        if tag:
            f = font(F_HEAD, int(36 * k))
            tw = int(d.textlength(tag, font=f) + 70 * k)
            card(img, (W - tw) // 2, int(y), tw, tag_h, kit.red, r=tag_h // 2)
            d = ImageDraw.Draw(img)
            d.text((W / 2, y + tag_h / 2), tag, font=f, fill=WHITE, anchor="mm")
            y += tag_h + int(30 * k)
        tt.draw(d, M, y, w)
        if sub:
            sub.draw(d, M, y + tt.h + 24 * k, w)
        return img.convert("RGB")

    # ---- slide nội dung
    bar = int(92 * k)
    kit.logo_pill(img, M, M, bar)
    f = font(F_BODY, int(40 * k), 700)
    d.text((W - M, M + bar / 2), f"{idx:02d} / {n:02d}", font=f, fill=WHITE if navy else kit.blue, anchor="rm")
    top = M + bar + int(30 * k)
    cx, cw = M, W - 2 * M
    pad = int(70 * k)
    inner = cw - 2 * pad
    banner = int(300 * k) if art is not None and not sl.get("anh_app") else 0
    for b in ([banner, 0] if banner else [0]):
        card_top = top + (b + int(30 * k) if b else 0)
        avail = H - M - card_top - 2 * pad
        blocks, total, sc = _layout(kit, sl, inner, avail, shots)
        if total <= avail and sc >= 0.94:  # có ảnh banner mà chữ vẫn đủ lớn
            break
    if b:
        img.alpha_composite(kit.photo(art, cw, b, int(40 * k)), (cx, top))
    card(img, cx, card_top, cw, H - M - card_top, WHITE, hexc(kit.pal["vien_the"]), r=int(48 * k), bw=max(2, int(3 * k)))
    d = ImageDraw.Draw(img)
    y = card_top + pad + max(0, (avail - total) / 2)
    _draw_blocks(d, blocks, cx + pad, y)
    return img.convert("RGB")


def render(data, row, settings, cfg, folder, art, shots):
    W, H = cfg["lich"]["rong"], cfg["lich"]["cao"]
    kit = Kit(cfg, settings, W, H)
    slides = clean(data)["slides"]
    n = len(slides)
    slides[0]["_tag"] = row.get("angle", "")
    slides[-1]["cta"] = data.get("cta", "")
    cover_art = art if art else (shots[0] if shots else None)
    kit.cover_is_shot = bool(shots) and not art
    names = []
    for i, sl in enumerate(slides, 1):
        im = slide(kit, sl, i, n, cover_art if i == 1 or not shots else None, shots)
        name = f"S{i:02d}.png"
        im.save(folder / name)
        names.append(name)
    # 2 ảnh CTA cuối, cùng khổ với bộ
    cta_cfg = {**cfg, "bo_cuc": {**cfg["bo_cuc"], "rong": W, "cao": H}}
    for j, code in enumerate([cfg["cta"]["chu_trong_khung"], None]):
        name = f"S{n + 1 + j:02d}.png"
        compose.compose_cta(settings, cta_cfg, code).save(folder / name)
        names.append(name)
    return names
