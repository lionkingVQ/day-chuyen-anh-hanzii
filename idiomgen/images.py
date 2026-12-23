"""Bước 2: vẽ nhân vật (chỉ hình, không chữ) bằng dịch vụ miễn phí."""
import base64
import io
import os
import random
import time
import urllib.parse

import requests
from PIL import Image


def build_prompt(item, settings, cfg) -> str:
    return f"{item['scene_en']}. {settings['style']}. {cfg['ve_anh']['hau_to_prompt']}"


def _cloudflare(prompt, seed, cfg) -> Image.Image:
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if not (acc and tok):
        raise RuntimeError("chưa có CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{cfg['ve_anh']['cloudflare_model']}"
    r = requests.post(url, headers={"Authorization": f"Bearer {tok}"}, timeout=180,
                      json={"prompt": prompt[:2048], "steps": cfg["ve_anh"].get("cloudflare_steps", 6)})
    # Flux-1-schnell trên Cloudflare không nhận tham số "seed" (báo lỗi 400), nên không gửi.
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:300]}")
    b64 = r.json()["result"]["image"]
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


_last_pollinations = [0.0]


def _pollinations(prompt, seed, cfg) -> Image.Image:
    # bản miễn phí: 1 ảnh mỗi ~45 giây cho mỗi IP, có logo nhỏ ở góc dưới (sẽ được cắt bỏ)
    wait = 46 - (time.time() - _last_pollinations[0])
    if wait > 0:
        print(f"    chờ {int(wait)} giây (giới hạn của Pollinations)…")
        time.sleep(wait)
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:1500])
    for attempt in range(3):
        r = requests.get(url, params={"width": 768, "height": 768, "seed": seed}, timeout=240)
        _last_pollinations[0] = time.time()
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
            im = Image.open(io.BytesIO(r.content)).convert("RGB")
            w, h = im.size
            return im.crop((0, 0, w, int(h * 0.93)))  # bỏ dải logo dưới đáy
        retry = int(r.headers.get("Retry-After", 60))
        print(f"    Pollinations {r.status_code}, thử lại sau {retry} giây…")
        time.sleep(retry)
    raise RuntimeError(f"Pollinations {r.status_code}")


PROVIDERS = {"cloudflare": _cloudflare, "pollinations": _pollinations}


def draw(item, settings, cfg, art_dir, seed=None):
    seed = seed or random.randint(1, 2_000_000_000)
    prompt = build_prompt(item, settings, cfg)
    errors = []
    for name in cfg["ve_anh"]["nha_cung_cap"]:
        try:
            im = PROVIDERS[name](prompt, seed, cfg)
            path = art_dir / f"{item['id']:02d}.png"
            im.save(path)
            item["art"] = {"file": path.name, "provider": name, "seed": seed, "prompt": prompt}
            return path
        except Exception as e:  # thử nhà cung cấp tiếp theo
            errors.append(f"{name}: {e}")
            print(f"    ! {name} lỗi: {e}")
    raise SystemExit("Không vẽ được ảnh:\n  " + "\n  ".join(errors))
