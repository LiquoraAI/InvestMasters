"""从 Wikimedia Commons 下载四位大师的 CC 授权照片，处理成油画风 9:16 肖像。

油画效果：MedianFilter 颜料平滑 + 色块量化 + 边缘线条 + 画布织纹/颗粒。
输出到 frontend/public/portraits/{agent}.jpg（前端 Portrait 组件优先加载照片）。
同时打印署名信息（CC 授权要求）。
"""
from __future__ import annotations

import io
import json
import sys as _sys
import pathlib as _pl

_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

import numpy as np
import requests
from PIL import Image, ImageEnhance, ImageFilter

OUT = _pl.Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "portraits"
OUT.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "InvestMasters/1.0 (portrait-fetch; contact: admin@liquora.ai)"}

PHOTOS = {
    "dalio": "File:Ray Dalio, Bridgewater Associates.jpg",
    "buffett": "File:Warren Buffett KU Visit.jpg",
    "soros": "File:George Soros - Festival Economia 2018 1.jpg",
    "wood": "File:Cathie Wood ARK Invest Photo.jpg",
}

# 部分照片人物偏右/偏左，给水平/垂直偏移微调裁剪中心（0.5=正中）
FOCUS = {
    "dalio": (0.5, 0.28),
    "buffett": (0.5, 0.30),
    "soros": (0.5, 0.30),
    "wood": (0.5, 0.30),
}

API = "https://commons.wikimedia.org/w/api.php"


def fetch_info(titles: dict) -> dict:
    r = requests.get(API, params={
        "action": "query", "titles": "|".join(titles.values()),
        "prop": "imageinfo", "iiprop": "url|extmetadata", "format": "json",
    }, headers=UA, timeout=30)
    r.raise_for_status()
    out = {}
    rev = {v: k for k, v in titles.items()}
    for p in r.json()["query"]["pages"].values():
        key = rev.get(p["title"])
        if key:
            out[key] = p["imageinfo"][0]
    return out


def crop_916(img: Image.Image, fx: float, fy: float) -> Image.Image:
    """裁成 9:16，焦点在 (fx, fy) 比例处（人脸）。"""
    w, h = img.size
    tw = min(w, int(h * 9 / 16))
    th = int(tw * 16 / 9)
    if th > h:
        th = h
        tw = int(th * 9 / 16)
    cx, cy = int(w * fx), int(h * fy)
    x0 = min(max(cx - tw // 2, 0), w - tw)
    y0 = min(max(cy - int(th * 0.35), 0), h - th)
    return img.crop((x0, y0, x0 + tw, y0 + th))


def oilify(img: Image.Image) -> Image.Image:
    W, H = 540, 960
    img = img.resize((W, H), Image.LANCZOS)
    # 1) 颜料平滑（多次中值滤波抹掉细节，像厚涂）
    small = img.resize((W // 2, H // 2), Image.LANCZOS)
    sm = small.filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.ModeFilter(5))
    sm = sm.filter(ImageFilter.MedianFilter(5))
    # 2) 色块量化（有限调色板）
    q = sm.quantize(colors=28, method=Image.Quantize.MEDIANCUT).convert("RGB")
    q = q.resize((W, H), Image.LANCZOS)
    # 3) 轮廓线条（原图边缘，柔化后叠暗）
    edges = img.filter(ImageFilter.FIND_EDGES).convert("L")
    edges = edges.filter(ImageFilter.GaussianBlur(1.2))
    edges = ImageEnhance.Contrast(edges).enhance(1.6)
    edge_arr = np.asarray(edges, dtype=np.int16)
    base = np.asarray(q, dtype=np.int16)
    painted = base - (edge_arr * 0.35).astype(np.int16)[..., None]
    painted = np.clip(painted, 0, 255)
    # 4) 画布织纹 + 颗粒
    yy, xx = np.mgrid[0:H, 0:W]
    weave = 7.0 * np.sin(xx * 0.9) * np.sin(yy * 0.9)
    grain = np.random.default_rng(7).normal(0, 4.0, (H, W))
    tex = (weave + grain)[..., None]
    out = np.clip(painted + tex, 0, 255).astype(np.uint8)
    res = Image.fromarray(out)
    res = ImageEnhance.Color(res).enhance(1.08)
    res = ImageEnhance.Contrast(res).enhance(1.05)
    return res


def main() -> None:
    infos = fetch_info(PHOTOS)
    credits = {}
    for agent, info in infos.items():
        url = info["url"]
        em = info.get("extmetadata", {})
        artist = em.get("Artist", {}).get("value", "unknown")
        import re
        artist = re.sub(r"<[^>]+>", "", artist).strip()
        lic = em.get("LicenseShortName", {}).get("value", "?")
        credits[agent] = {"title": PHOTOS[agent], "artist": artist, "license": lic,
                          "source": f"https://commons.wikimedia.org/wiki/{PHOTOS[agent].replace(' ', '_')}"}
        print(f"[{agent}] 下载 {url}")
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        img.save(OUT / f"{agent}_original.jpg", quality=92)
        fx, fy = FOCUS[agent]
        oil = oilify(crop_916(img, fx, fy))
        oil.save(OUT / f"{agent}.jpg", quality=90)
        print(f"[{agent}] 油画完成 -> {agent}.jpg  ({artist}, {lic})")

    (OUT / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2))
    print("\n== 署名（CC 要求）==")
    for a, c in credits.items():
        print(f"  {a}: {c['artist']} · {c['license']} · {c['source']}")


if __name__ == "__main__":
    main()