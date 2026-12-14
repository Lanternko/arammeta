"""Fixed Open Graph cards (1200x630) for the main tabs, articles and 命定武器.

Champion pages get data cards (``champion_og``).  Every other shareable page
used to inherit one 512x512 thumbnail of the current top champion, which reads
as "this link is about that champion".  These cards carry only the page name,
one line of copy and the brand wordmark over a fixed wall of game icons, so
they change only when the copy or the layout changes -- not with the data.

They are few (~40 files) and stable, so they are committed under ``docs/og/``
(served from the site origin) and redrawn only when their content key changes.
``apply_static_og_cards`` then swaps the inherited og:image / twitter:image
tags on the HTML this build already wrote.
"""
from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from .champion_og import (
    ACCENT, BG, HEIGHT, MUTED, TEXT, WIDTH,
    AssetFetchError, _font, _ramp, _rounded, fetch_image,
)

log = logging.getLogger(__name__)

RENDER_VERSION = 1
OG_DIR = "og"
MANIFEST_NAME = "cards.json"
# Item icons come from DDragon; pin the version so a patch bump does not
# redraw (and re-commit) every card that only shows item art.
ITEM_DDV = "16.24.1"
DARK_TILE = (26, 29, 33)  # site dark panel, the in-game augment card look
DESTINY_ITEMS = (
    3031, 3089, 3078, 3153, 3071, 3157, 6672, 3124, 3036, 3115, 6655, 3742,
    3068, 3075, 3065, 3100, 6653, 3135, 3046, 3094, 3508, 6333, 3026, 3110,
    3143, 3748, 3074, 6610, 3161, 3091, 3302, 3087, 3165, 4645, 3116, 3504,
)

_LANG_PREFIX = {"zh-Hant": "", "zh-Hans": "zh-cn/", "en": "en/"}
_FILE_SUFFIX = {"zh-Hant": "", "zh-Hans": "-zh-cn", "en": "-en"}

_MODE = {"zh-Hant": "海克斯大亂鬥", "zh-Hans": "海克斯大乱斗", "en": "ARAM Mayhem"}

# key -> (routes relative to the locale prefix, wall, {lang: (kicker, title, sub)})
PAGES: dict[str, tuple[tuple[str, ...], str, dict[str, tuple[str, str, str]]]] = {
    "champions": (("", "champions/"), "champions", {
        "zh-Hant": (_MODE["zh-Hant"], "英雄勝率排行", "每隻英雄的勝率、增幅與出裝"),
        "zh-Hans": (_MODE["zh-Hans"], "英雄胜率排行", "每个英雄的胜率、海克斯与出装"),
        "en": (_MODE["en"], "Champion tier list", "Win rates, augments and builds"),
    }),
    "augments": (("augments/",), "augments", {
        "zh-Hant": (_MODE["zh-Hant"], "增幅排行", "每個增幅的勝率與選用率"),
        "zh-Hans": (_MODE["zh-Hans"], "海克斯排行", "每个海克斯的胜率与选用率"),
        "en": (_MODE["en"], "Augment tier list", "Win and pick rates for every augment"),
    }),
    "pools": (("augments/pools/",), "augments", {
        "zh-Hant": (_MODE["zh-Hant"], "增幅池與抽卡權重", "每一輪可能抽到哪些增幅"),
        "zh-Hans": (_MODE["zh-Hans"], "海克斯池与抽卡权重", "每一轮可能抽到哪些海克斯"),
        "en": (_MODE["en"], "Augment pools", "What each augment roll can offer"),
    }),
    "draft": (("draft/",), "champions", {
        "zh-Hant": (_MODE["zh-Hant"], "選角分析", "填入雙方陣容，預測勝率"),
        "zh-Hans": (_MODE["zh-Hans"], "选角分析", "填入双方阵容，预测胜率"),
        "en": (_MODE["en"], "Team draft analyzer", "Enter both teams, see who is favored"),
    }),
    "game": (("game/",), "champions", {
        "zh-Hant": (_MODE["zh-Hant"], "Meta Pick", "大亂鬥選角小遊戲"),
        "zh-Hans": (_MODE["zh-Hans"], "Meta Pick", "海克斯大乱斗选角小游戏"),
        "en": (_MODE["en"], "Meta Pick", "The ARAM Mayhem draft game"),
    }),
    "changes": (("changes/",), "champions", {
        "zh-Hant": (_MODE["zh-Hant"], "版本變動", "改版後誰變強、誰變弱"),
        "zh-Hans": (_MODE["zh-Hans"], "版本变动", "改版后谁变强、谁变弱"),
        "en": (_MODE["en"], "Patch changes", "Who got stronger and weaker this patch"),
    }),
    "destiny": (("augments/weapon-of-destiny/",), "items", {
        "zh-Hant": (_MODE["zh-Hant"], "命定武器推薦裝備", "每隻英雄第一件傳說裝備該選哪件"),
        "zh-Hans": (_MODE["zh-Hans"], "命定武器推荐装备", "每个英雄第一件传说装备该选哪件"),
        "en": (_MODE["en"], "Weapon of Destiny", "The best first Legendary item"),
    }),
    "column": (("column/",), "champions", {
        "zh-Hant": ("專欄", "用數據讀懂大亂鬥", ""),
        "zh-Hans": ("专栏", "用数据读懂大乱斗", ""),
        "en": ("Articles", "Reading ARAM Mayhem through data", ""),
    }),
}

_COLUMN_KICKER = {"zh-Hant": "專欄", "zh-Hans": "专栏", "en": "Articles"}


# --------------------------------------------------------------------------- specs

def _wall_sources(docs: Path, wall: str, salt: str, n: int = 36) -> list[str]:
    """Pick a fixed set of icons for a background wall.

    Files are ranked by sha1(salt + name) and the lowest ``n`` are kept, so a
    new champion or augment only changes a wall when it happens to rank in.
    """
    if wall == "items":
        return [f"https://ddragon.leagueoflegends.com/cdn/{ITEM_DDV}/img/item/{i}.png" for i in DESTINY_ITEMS[:n]]
    if wall == "augments":
        # Prismatic and gold augments: the silver ones are near-grey on a light card.
        try:
            augs = json.loads((docs / "api" / "tier-list.json").read_text(encoding="utf-8")).get("augs") or {}
        except (OSError, ValueError):
            augs = {}
        icons = sorted({
            str(a.get("icon")) for a in augs.values()
            if isinstance(a, dict) and a.get("rarity") in ("kPrismatic", "kGold")
            and str(a.get("icon") or "").startswith("assets/icons/") and (docs / str(a.get("icon"))).is_file()
        })
        ranked = sorted(icons, key=lambda rel: hashlib.sha1(f"{salt}:{rel}".encode()).hexdigest())
        return ranked[:n]
    else:
        folder, names = "assets/champ-icons", [
            p.name for p in (docs / "assets" / "champ-icons").glob("*.webp") if p.stem.isdigit()
        ]
    ranked = sorted(names, key=lambda name: hashlib.sha1(f"{salt}:{name}".encode()).hexdigest())
    return [f"{folder}/{name}" for name in ranked[:n]]


def _split_title(title: str) -> tuple[str, str]:
    """'拔劍吧：誰用最強，怎麼出裝' -> ('拔劍吧', '誰用最強，怎麼出裝'); same for 'A: b'."""
    for sep in ("：", ": "):
        head, found, tail = title.partition(sep)
        if found and head.strip() and tail.strip():
            tail = tail.strip()
            return head.strip(), tail[:1].upper() + tail[1:]
    return title, ""


def card_specs(docs: Path, *, articles=None) -> list[dict]:
    """Every fixed card: file stem, the HTML files it applies to, and its content."""
    docs = Path(docs)
    specs: list[dict] = []
    for key, (routes, wall, copy) in PAGES.items():
        for lang, (kicker, title, sub) in copy.items():
            prefix = _LANG_PREFIX[lang]
            specs.append({
                "stem": f"{key}{_FILE_SUFFIX[lang]}",
                "lang": lang,
                "html": [f"{prefix}{route}index.html" for route in routes],
                "kicker": kicker, "title": title, "sub": sub,
                "wall": _wall_sources(docs, wall, key),
                "dark_tiles": wall == "augments",
            })
    for page in articles or ():
        rel = page.relative_dir.strip("/")
        parts = rel.split("/")
        if "column" not in parts or parts[-1] == "column":
            continue  # article index pages use the shared "column" card
        article_id = parts[-1]
        lang = page.html_lang
        title, sub = _split_title(page.title)
        specs.append({
            "stem": f"column-{article_id}{_FILE_SUFFIX.get(lang, '')}",
            "lang": lang,
            "html": [f"{rel}/index.html"],
            "kicker": _COLUMN_KICKER.get(lang, "Articles"),
            "title": title, "sub": sub,
            "wall": _wall_sources(docs, "champions", article_id),
            "dark_tiles": False,
        })
    return specs


def content_key(spec: dict) -> str:
    raw = json.dumps(
        {k: spec[k] for k in ("lang", "kicker", "title", "sub", "wall", "dark_tiles")} | {"v": RENDER_VERSION},
        ensure_ascii=False, sort_keys=True,
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- drawing

_PUNCT = "，、：；？！。,.:;?!"


def _wrap(draw, text: str, font, width: int, max_lines: int) -> list[str] | None:
    """Greedy wrap by words (spaces) or characters (CJK); None if it needs more lines."""
    if not text:
        return []
    # Segments end after a space or CJK punctuation; a segment too wide for a
    # line on its own falls back to single characters.
    segments, cur = [], ""
    for ch in text:
        cur += ch
        if ch == " " or ch in _PUNCT:
            segments.append(cur)
            cur = ""
    if cur:
        segments.append(cur)
    def visible(t: str) -> str:
        # Trailing punctuation may hang past the edge, as in CJK typesetting.
        return t.rstrip(" " + _PUNCT)

    tokens: list[str] = []
    for seg in segments:
        if draw.textlength(visible(seg), font=font) <= width:
            tokens.append(seg)
            continue
        for ch in seg:  # never start a line with punctuation
            if ch in _PUNCT and tokens:
                tokens[-1] += ch
            else:
                tokens.append(ch)
    lines: list[str] = []
    cur = ""
    for tok in tokens:
        trial = cur + tok
        if draw.textlength(visible(trial), font=font) <= width:
            cur = trial
            continue
        if not cur.strip():
            return None
        lines.append(cur.rstrip())
        cur = tok.lstrip()
    if cur.strip():
        lines.append(cur.rstrip())
    return lines if len(lines) <= max_lines else None


def _load_local(docs: Path, rel: str):
    from PIL import Image

    with Image.open(docs / rel) as im:
        return im.convert("RGBA")


def _draw_wall(canvas, images: list, *, dark_tiles: bool = False) -> None:
    """Grid of rounded icon tiles on the right, faded into the background."""
    from PIL import Image, ImageChops, ImageDraw

    tile, gap, x0, y0 = 100, 14, 598, -36
    step = tile + gap
    cols = (WIDTH - x0) // step + 1
    rows = (HEIGHT - y0) // step + 1
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    i = 0
    for r in range(rows):
        for c in range(cols):
            x, y = x0 + c * step + (step // 2 if r % 2 else 0), y0 + r * step
            img = images[i % len(images)] if images else None
            i += 1
            if img is None:
                draw.rounded_rectangle((x, y, x + tile - 1, y + tile - 1), radius=20, fill=(222, 226, 233, 255))
                continue
            flat = Image.new("RGBA", img.size, (DARK_TILE if dark_tiles else BG) + (255,))
            flat.alpha_composite(img)
            rgb, mask = _rounded(flat, tile, 20)
            layer.paste(rgb, (x, y), mask)
            draw.rounded_rectangle((x, y, x + tile - 1, y + tile - 1), radius=20, outline=(0, 0, 0, 30), width=2)
    # Calm the colours a little, then fade in from the text side.
    wash = Image.new("RGBA", canvas.size, BG + (56,))
    layer.alpha_composite(wash)
    ramp = _ramp(WIDTH, [(0, 0), (0.50, 0), (0.74, 235), (1, 255)])
    fade = Image.new("L", (WIDTH, 1))
    fade.putdata(ramp)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), fade.resize(canvas.size)))
    canvas.alpha_composite(layer)


def render_card(spec: dict, docs: Path, fetch: Callable[[str], object] = fetch_image):
    from PIL import Image, ImageDraw

    docs = Path(docs)
    lang = spec["lang"]
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), BG + (255,))

    images = []
    for src in spec.get("wall") or ():
        try:
            images.append(fetch(src).convert("RGBA") if src.startswith("http") else _load_local(docs, src))
        except (AssetFetchError, OSError, ValueError):
            images.append(None)
    _draw_wall(canvas, images, dark_tiles=bool(spec.get("dark_tiles")))

    # Keep the text column readable over whatever sits behind it.
    col = Image.new("L", (WIDTH, 1))
    col.putdata(_ramp(WIDTH, [(0, 255), (0.46, 240), (0.62, 0), (1, 0)]))
    shade = Image.new("RGBA", canvas.size, BG + (0,))
    shade.putalpha(col.resize(canvas.size))
    canvas.alpha_composite(shade)

    draw = ImageDraw.Draw(canvas)
    # Wordmark, same as the champion card.
    wm_a, wm_m = _font(44, brand=True), _font(44, "bold", brand=True)
    draw.text((64, 42), "aram", font=wm_a, fill=MUTED)
    draw.text((64 + draw.textlength("aram", font=wm_a), 42), "meta", font=wm_m, fill=ACCENT)

    text_w = 600
    kicker_font = _font(30, "bold", lang=lang)
    sub_font = _font(32, "medium", lang=lang)
    sub_lines = _wrap(draw, spec.get("sub") or "", sub_font, text_w, 2) or []

    title_lines: list[str] = []
    attempts = [(size, 1) for size in range(96, 67, -4)] + [(size, 2) for size in range(88, 47, -4)]
    for size, max_lines in attempts:
        title_font = _font(size, "black", lang=lang)
        wrapped = _wrap(draw, spec["title"], title_font, text_w, max_lines)
        if wrapped:
            title_lines = wrapped
            break
    else:
        size = 48
        title_font = _font(size, "black", lang=lang)
        title_lines = [spec["title"]]

    title_lh = round(size * 1.18)
    sub_lh = 46
    block_h = 44 + len(title_lines) * title_lh + (18 + len(sub_lines) * sub_lh if sub_lines else 0)
    y = max(150, (HEIGHT - block_h) // 2 + 20)

    draw.text((66, y), spec["kicker"], font=kicker_font, fill=ACCENT)
    y += 44
    for line in title_lines:
        draw.text((62, y + title_lh // 2), line, font=title_font, fill=TEXT, anchor="lm")
        y += title_lh
    if sub_lines:
        y += 18
        for line in sub_lines:
            draw.text((66, y + sub_lh // 2), line, font=sub_font, fill=MUTED, anchor="lm")
            y += sub_lh

    draw.text((66, HEIGHT - 58), "arammeta.com", font=_font(26, brand=True), fill=MUTED)
    return canvas.convert("RGB")


# --------------------------------------------------------------------------- build

def _load_manifest(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def write_static_og_cards(
    docs: Path, *, articles=None, fetch: Callable[[str], object] = fetch_image,
) -> tuple[list[tuple[dict, str]], list[Path]]:
    """Draw any card whose content changed; return [(spec, version)] and written files."""
    docs = Path(docs)
    out_dir = docs / OG_DIR
    manifest_path = out_dir / MANIFEST_NAME
    manifest = _load_manifest(manifest_path)
    ready: list[tuple[dict, str]] = []
    written: list[Path] = []
    changed = False
    for spec in card_specs(docs, articles=articles):
        key = content_key(spec)
        path = out_dir / f"{spec['stem']}.jpg"
        entry = manifest.get(spec["stem"])
        if isinstance(entry, dict) and entry.get("key") == key and entry.get("hash") and path.is_file():
            ready.append((spec, str(entry["hash"])))
            continue
        try:
            img = render_card(spec, docs, fetch)
        except (OSError, ValueError) as exc:
            log.warning("[og-static] keep site image for %s: %s", spec["stem"], exc)
            continue
        buf = BytesIO()
        img.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
        raw = buf.getvalue()
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        version = hashlib.sha1(raw).hexdigest()[:10]
        manifest[spec["stem"]] = {"key": key, "hash": version}
        changed = True
        written.append(path)
        ready.append((spec, version))
    if changed:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
        written.append(manifest_path)
    return ready, written


def apply_static_og_cards(docs: Path, *, site_url: str, articles=None, fetch=fetch_image) -> list[Path]:
    """Draw changed cards, then point each page's og:image / twitter:image at its card."""
    from .champion_shell import _replace_og_image

    docs = Path(docs)
    origin = (site_url or "").strip().rstrip("/")
    if not origin.startswith("http"):
        return []
    ready, written = write_static_og_cards(docs, articles=articles, fetch=fetch)
    for spec, version in ready:
        url = f"{origin}/{OG_DIR}/{spec['stem']}.jpg?v={version}"
        alt = f"{spec['title']} · arammeta"
        for rel in spec["html"]:
            page = docs / rel
            if not page.is_file():
                continue
            src = page.read_text(encoding="utf-8")
            out = _replace_og_image(src, url, alt=alt)
            if "twitter:card" not in out:
                out = out.replace("</head>", "<meta name='twitter:card' content='summary_large_image'></head>", 1)
            if out != src:
                page.write_text(out, encoding="utf-8")
                written.append(page)
    return written
