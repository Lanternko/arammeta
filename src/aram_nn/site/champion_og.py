"""Per-champion Open Graph cards (1200x630) for /champions/<slug>/ share previews.

The card mirrors the champion page banner in the light theme: splash art faded
into the page background, icon + name, win rate / pick rate with their ranks,
and the recommended build (5 items, in order).  Numbers come from the snapshot
this build already published (api/tier-list.json + api/champions/<cid>.json),
using the same rules as site.js ``championOverviewStats`` / ``buildQuickOverview``
so the preview never disagrees with the page.

Rendered JPEGs live outside the Git repository (default ``~/.cache/arammeta/og-cards``)
and are uploaded to Cloudflare Pages (``og.arammeta.com``) via Direct Upload.
Only the lightweight, path-free manifest ``champions/og-cards.json`` is tracked
with the site build so ``--shell-only`` resolves ``?v=<hash>`` URLs in
milliseconds without redrawing unchanged cards or touching DDragon.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from aram_nn.site.champion_rates import browser_percent

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 1200, 630
RENDER_VERSION = 2
MANIFEST_NAME = "og-cards.json"
DEFAULT_OG_BASE_URL = "https://og.arammeta.com"
DEFAULT_PAGES_PROJECT = "arammeta-og"

FONT_DIR = Path(__file__).with_name("fonts")
ASSET_CACHE = Path(os.environ.get("ARAM_OG_ASSET_CACHE") or Path.home() / ".cache" / "arammeta" / "og-assets")
DEFAULT_CARDS_DIR = Path(os.environ.get("ARAM_OG_CARDS_DIR") or Path.home() / ".cache" / "arammeta" / "og-cards")

# Open-source SIL-OFL Noto Sans variable fonts (cross-platform, replaces Windows-only MS YaHei).
_NOTO_URLS = {
    "NotoSansTC[wght].ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanstc/NotoSansTC%5Bwght%5D.ttf",
    "NotoSansSC[wght].ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf",
}
_VALID_HASH_RE = re.compile(r"^[0-9a-f]{6,40}$")

# Light-theme tokens (scripts/templates/site.css :root[data-theme="light"]).
BG = (243, 245, 249)
TEXT = (26, 30, 38)
MUTED = (91, 100, 114)
ACCENT = (157, 78, 221)
WR_HI = (1, 120, 53)      # --wr-5
WR_LO = (197, 28, 51)     # --wr-1

LOCALES = {
    # language: (file name, name key, copy)
    "zh-Hant": ("og.jpg", "name_zh", {"wr": "勝率", "pick": "選用率", "build": "推薦出裝", "core": "推薦核心"}),
    "zh-Hans": ("og-zh-cn.jpg", "name_cn", {"wr": "胜率", "pick": "选用率", "build": "推荐出装", "core": "推荐核心"}),
    "en": ("og-en.jpg", "name_en", {"wr": "Win rate", "pick": "Pick rate", "build": "Recommended build", "core": "Recommended core"}),
}

_PAGES_HEADERS = (
    "/champions/*\n"
    "  Cache-Control: public, max-age=31536000, immutable\n"
)


class AssetFetchError(RuntimeError):
    """Raised when a required DDragon asset cannot be fetched or decoded."""

    def __init__(self, kind: str, url: str) -> None:
        self.kind = kind
        self.url = url
        super().__init__(f"failed to fetch {kind} asset: {url}")


def resolve_og_base_url(site_url: str, og_base_url: str = "") -> str:
    """Origin serving /champions/<slug>/<file>?v=<hash>."""
    explicit = (og_base_url or os.environ.get("ARAM_OG_BASE_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    origin = (site_url or "").strip().rstrip("/")
    if origin.startswith(("https://arammeta.com", "http://arammeta.com")):
        return DEFAULT_OG_BASE_URL
    if origin.startswith("http"):
        return origin
    return ""


# --------------------------------------------------------------------------- data

def champion_ranks(champs: dict) -> dict[str, dict]:
    """Win-rate and pick ranks exactly as site.js championOverviewStats."""
    peers = []
    for cid, row in (champs or {}).items():
        if not isinstance(row, dict):
            continue
        try:
            wr, games = float(row.get("wr")), float(row.get("g"))
        except (TypeError, ValueError, AttributeError):
            continue
        if math.isfinite(wr) and math.isfinite(games) and games > 0:
            peers.append((str(cid), wr, games))

    def rank(index: int) -> dict[str, int]:
        ordered = sorted(peers, key=lambda p: (-p[index], int(p[0]) if p[0].isdigit() else 0))
        return {cid: i + 1 for i, (cid, *_rest) in enumerate(ordered)}

    wr_rank, pick_rank = rank(1), rank(2)
    return {
        cid: {"wr_rank": wr_rank[cid], "pick_rank": pick_rank[cid], "total": len(peers)}
        for cid, *_ in peers
    }


def recommended_build(shard: dict) -> tuple[list[int], bool]:
    """Item ids of the page's 推薦出裝 (site.js buildQuickOverview, route 0), boots excluded."""
    groups = [
        g for g in (((shard or {}).get("itemClusters") or {}).get("groups") or [])
        if isinstance(g, dict)
    ]
    if not groups:
        return [], False

    def route_wr(g: dict) -> float:
        quick = g.get("quickCore") or {}
        value = quick.get("wr") if isinstance(quick, dict) and quick.get("items") else g.get("wr")
        try:
            v = float(value or 0)
            return v if math.isfinite(v) else 0.0
        except (TypeError, ValueError):
            return 0.0

    group = sorted(groups, key=route_wr, reverse=True)[0]
    quick = group.get("quickCore") if isinstance(group.get("quickCore"), dict) else {}
    core = quick.get("items") if quick.get("items") else (group.get("core") or [])
    completion = group.get("completion") or []
    boot = group.get("routeBoot") if isinstance(group.get("routeBoot"), dict) else None

    def _ids(rows) -> list[int]:
        out: list[int] = []
        for r in rows or []:
            if not isinstance(r, dict) or r.get("id") is None:
                continue
            try:
                out.append(int(r["id"]))
            except (TypeError, ValueError):
                continue
        return out

    comp_ids, core_ids = _ids(completion), _ids(core)
    boot_id = -1
    if boot and boot.get("id") is not None:
        try:
            boot_id = int(boot["id"])
        except (TypeError, ValueError):
            boot_id = -1
    try:
        comp_games = float(group.get("completionGames") or 0)
    except (TypeError, ValueError):
        comp_games = 0.0
    complete = (
        len(comp_ids) > len(core_ids) + 1
        and comp_games > 0
        and all(i in comp_ids for i in core_ids)
        and boot_id >= 0
        and boot_id in comp_ids
    )
    items = [i for i in comp_ids if i != boot_id] if complete else core_ids
    return items[:5], complete


_SPLASH_ALIAS_OVERRIDES = {
    # DDragon centered splash uses legacy camelCase for Fiddlesticks.
    "Fiddlesticks": "FiddleSticks",
}


def card_data(
    *, route: dict, language: str, tier: dict, shard: dict,
    ranks: dict, total_games: int | None,
) -> dict | None:
    cid = str(route.get("cid"))
    champ = (tier.get("champs") or {}).get(cid)
    if not isinstance(champ, dict):
        return None
    try:
        wr = float(champ.get("wr"))
        games = float(champ.get("g") or 0)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(wr) and 0.0 <= wr <= 1.0 and math.isfinite(games) and games > 0):
        return None
    _file, name_key, copy = LOCALES[language]
    rank = ranks.get(cid) or {}
    items, complete = recommended_build(shard)
    icon_url = str(champ.get("image") or "").strip()
    alias = icon_url.rsplit("/", 1)[-1].removesuffix(".png") or str(champ.get("alias") or "").strip()
    ddv = str(tier.get("ddv") or "").strip()
    name = str(route.get(name_key) or route.get("name_zh") or route.get("name_en") or "").strip()
    if not name or not icon_url or not alias:
        return None
    splash_alias = _SPLASH_ALIAS_OVERRIDES.get(alias, alias)
    has_pick = bool(total_games and total_games > 0)
    return {
        "v": RENDER_VERSION,
        "lang": language,
        "name": name,
        "icon": icon_url,
        "splash": f"https://ddragon.leagueoflegends.com/cdn/img/champion/centered/{splash_alias}_0.jpg",
        "wr": browser_percent(wr),
        "wr_tone": "hi" if wr >= 0.52 else "lo" if wr < 0.48 else "mid",
        "pick": browser_percent(games / total_games) if has_pick else "",
        "wr_rank": f"#{rank['wr_rank']} / {rank['total']}" if rank else "",
        "pick_rank": f"#{rank['pick_rank']} / {rank['total']}" if rank and has_pick else "",
        "items": [f"https://ddragon.leagueoflegends.com/cdn/{ddv}/img/item/{i}.png" for i in items] if ddv else [],
        "labels": {"wr": copy["wr"], "pick": copy["pick"], "build": copy["build" if complete else "core"]},
    }


def content_key(data: dict) -> str:
    return hashlib.sha1(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- assets & fonts

def fetch_image(url: str, *, timeout: float = 10.0):
    """Download (with an on-disk cache) and open an image; None on failure."""
    from PIL import Image

    if not url:
        return None
    path = ASSET_CACHE / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".bin")
    data: bytes | None = None
    from_cache = False
    if path.is_file():
        try:
            data = path.read_bytes()
            from_cache = True
        except OSError:
            data = None
    if data is None:
        try:
            import httpx

            resp = httpx.get(url, timeout=timeout, follow_redirects=True)
            resp.raise_for_status()
            data = resp.content
        except Exception:
            return None
    try:
        img = Image.open(BytesIO(data))
        img.load()
    except Exception:
        # Remove corrupt cached file if any, never cache undecodable bytes.
        if from_cache:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        return None
    if not from_cache:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        except OSError:
            pass
    return img


def _ensure_noto_font(filename: str) -> Path | None:
    """Download open-source Noto Sans variable font into ASSET_CACHE/fonts on demand."""
    url = _NOTO_URLS.get(filename)
    if not url:
        return None
    dest = ASSET_CACHE / "fonts" / filename
    if dest.is_file() and dest.stat().st_size > 1_000_000:
        return dest
    try:
        import httpx

        resp = httpx.get(url, timeout=30.0, follow_redirects=True)
        resp.raise_for_status()
        if len(resp.content) < 1_000_000:
            return None
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(resp.content)
        tmp.replace(dest)
        return dest
    except Exception as exc:
        log.warning("[og-cards] failed to download font %s: %s", filename, exc)
        return None


def _noto_candidates(lang: str, axis: int) -> list[Path]:
    """Cross-platform open-source Noto Sans TC / SC search paths (no Windows-only fonts)."""
    weight_file = "NotoSansCJK-Bold.ttc" if axis >= 700 else "NotoSansCJK-Regular.ttc"
    sc_names = (
        FONT_DIR / "NotoSansSC[wght].ttf",
        FONT_DIR / "NotoSansSC-VF.ttf",
        ASSET_CACHE / "fonts" / "NotoSansSC[wght].ttf",
        Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
        Path("/usr/share/fonts/opentype/noto") / ("NotoSansCJKsc-Bold.otf" if axis >= 700 else "NotoSansCJKsc-Regular.otf"),
        Path("/usr/share/fonts/noto-cjk") / weight_file,
        Path("/usr/share/fonts/opentype/noto") / weight_file,
        Path("/Library/Fonts/NotoSansSC-VF.ttf"),
    )
    tc_names = (
        FONT_DIR / "NotoSansTC[wght].ttf",
        FONT_DIR / "NotoSansTC-VF.ttf",
        ASSET_CACHE / "fonts" / "NotoSansTC[wght].ttf",
        Path("C:/Windows/Fonts/NotoSansTC-VF.ttf"),
        Path("/usr/share/fonts/opentype/noto") / ("NotoSansCJKtc-Bold.otf" if axis >= 700 else "NotoSansCJKtc-Regular.otf"),
        Path("/usr/share/fonts/noto-cjk") / weight_file,
        Path("/usr/share/fonts/opentype/noto") / weight_file,
        Path("/Library/Fonts/NotoSansTC-VF.ttf"),
    )
    return list(sc_names) if lang == "zh-Hans" else list(tc_names)


def _font(size: int, weight: str = "regular", *, brand: bool = False, lang: str = "zh-Hant"):
    from PIL import ImageFont

    if brand:
        path = FONT_DIR / ("outfit-700.ttf" if weight == "bold" else "outfit-500.ttf")
        if path.is_file():
            return ImageFont.truetype(str(path), size)

    axis = {"regular": 400, "medium": 500, "bold": 700, "black": 800}[weight]

    def _load(path: Path):
        font = ImageFont.truetype(str(path), size)
        try:
            font.set_variation_by_axes([axis])
        except Exception:
            pass
        return font

    for candidate in _noto_candidates(lang, axis):
        if candidate.is_file():
            try:
                return _load(candidate)
            except Exception:
                continue

    # Auto-fetch the open-source Noto Sans variable font for this locale if absent locally.
    primary_file = "NotoSansSC[wght].ttf" if lang == "zh-Hans" else "NotoSansTC[wght].ttf"
    downloaded = _ensure_noto_font(primary_file)
    if downloaded is not None:
        try:
            return _load(downloaded)
        except Exception:
            pass

    # Fallback: if zh-Hans font couldn't be downloaded offline, try local TC Noto.
    if lang == "zh-Hans":
        for candidate in _noto_candidates("zh-Hant", axis):
            if candidate.is_file():
                try:
                    return _load(candidate)
                except Exception:
                    continue

    return ImageFont.load_default(size)


# --------------------------------------------------------------------------- drawing

def _ramp(length: int, stops: list[tuple[float, int]]):
    """1-D alpha ramp through (position 0..1, alpha) stops."""
    out = []
    for i in range(length):
        t = i / max(1, length - 1)
        for (p0, a0), (p1, a1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                out.append(int(a0 + (a1 - a0) * ((t - p0) / max(1e-9, p1 - p0))))
                break
        else:
            out.append(stops[-1][1])
    return out


def _rounded(img, size: int, radius: int):
    from PIL import Image, ImageDraw

    img = img.convert("RGB").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius=radius * 4, fill=255)
    return img, mask.resize((size, size), Image.LANCZOS)


def _paste_tile(canvas, img, xy: tuple[int, int], size: int, radius: int) -> None:
    from PIL import Image, ImageDraw

    x, y = xy
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    tile, mask = _rounded(img, size, radius)
    layer.paste(tile, (x, y), mask)
    draw.rounded_rectangle((x, y, x + size - 1, y + size - 1), radius=radius, outline=(0, 0, 0, 40), width=2)
    canvas.alpha_composite(layer)


def render_card(data: dict, fetch: Callable[[str], object] = fetch_image):
    """Render one 1200x630 RGB card.

    Raises ``AssetFetchError`` if any required DDragon image (splash, champion
    icon, or listed item icon) cannot be fetched, so callers fall back to the
    site-wide OG image rather than publishing a half-blank card.
    """
    from PIL import Image, ImageDraw

    splash_url = data.get("splash", "")
    splash = fetch(splash_url) if splash_url else None
    if splash_url and splash is None:
        raise AssetFetchError("splash", splash_url)

    icon_url = data.get("icon", "")
    icon_img = fetch(icon_url) if icon_url else None
    if icon_url and icon_img is None:
        raise AssetFetchError("icon", icon_url)

    items = list(data.get("items") or [])[:5]
    item_imgs = []
    for url in items:
        img = fetch(url)
        if img is None:
            raise AssetFetchError("item", url)
        item_imgs.append(img)

    canvas = Image.new("RGBA", (WIDTH, HEIGHT), BG + (255,))

    # Splash: covers the right side, faded into the background like .champ-hero-art.
    if splash is not None:
        box_x, box_w = 400, WIDTH - 400
        scale = max(box_w / splash.width, HEIGHT / splash.height)
        art = splash.convert("RGB").resize((round(splash.width * scale), round(splash.height * scale)), Image.LANCZOS)
        left = round((art.width - box_w) * 0.7)
        top = round((art.height - HEIGHT) * 0.22)
        art = art.crop((left, top, left + box_w, top + HEIGHT))
        horiz = _ramp(box_w, [(0, 0), (0.25, 70), (0.55, 255), (1, 255)])
        vert = _ramp(HEIGHT, [(0, 60), (0.2, 255), (0.55, 255), (0.92, 0), (1, 0)])
        mask = Image.new("L", (box_w, HEIGHT))
        mask.putdata([h * v // 255 for v in vert for h in horiz])
        canvas.paste(art, (box_x, 0), mask)

    draw = ImageDraw.Draw(canvas)
    x0 = 64
    lang = data.get("lang", "zh-Hant")

    # Wordmark: lowercase, "aram" 500 muted + "meta" 700 accent (DESIGN.md).
    aram_font, meta_font = _font(44, "medium", brand=True), _font(44, "bold", brand=True)
    draw.text((x0, 42), "aram", font=aram_font, fill=MUTED)
    draw.text((x0 + draw.textlength("aram", font=aram_font), 42), "meta", font=meta_font, fill=ACCENT)

    # Shift hero + stats vertically downward when no item build is available
    # (e.g. brand-new champion) so the card stays balanced without a bottom void.
    has_items = bool(item_imgs)
    icon_size = 156
    icon_y = 132 if has_items else 176
    panel_y = 322 if has_items else 376
    panel_h = 122

    # Identity: icon + name.
    if icon_img is not None:
        _paste_tile(canvas, icon_img, (x0, icon_y), icon_size, 30)
    name = data.get("name", "")
    name_x = x0 + icon_size + 30
    size = 96
    while size > 36 and draw.textlength(name, font=_font(size, "black", lang=lang)) > WIDTH - name_x - 64:
        size -= 4
    draw.text((name_x, icon_y + icon_size // 2), name, font=_font(size, "black", lang=lang), fill=TEXT, anchor="lm")

    # Stats panel: win rate + pick rate, each with its rank.
    labels = data.get("labels", {})
    stats = [(labels.get("wr", ""), data.get("wr", ""), data.get("wr_rank", ""), data.get("wr_tone"))]
    if data.get("pick"):
        stats.append((labels.get("pick", ""), data["pick"], data.get("pick_rank", ""), "mid"))

    max_panel_w = WIDTH - x0 * 2
    val_size, pad, rank_gap = 56, 28, 12
    while True:
        label_font = _font(24, "medium", lang=lang)
        value_font = _font(val_size, "black", lang=lang)
        rank_font = _font(24, "bold", lang=lang)
        widths = []
        for label, value, rank, _tone in stats:
            body = draw.textlength(value, font=value_font) + (rank_gap + draw.textlength(rank, font=rank_font) if rank else 0)
            widths.append(round(max(body, draw.textlength(label, font=label_font))) + pad * 2)
        if sum(widths) <= max_panel_w or val_size <= 38:
            break
        val_size -= 4
        pad = max(18, pad - 2)

    panel = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle(
        (x0, panel_y, x0 + sum(widths), panel_y + panel_h), radius=18,
        fill=(255, 255, 255, 222), outline=(0, 0, 0, 26), width=2)
    canvas.alpha_composite(panel)
    draw = ImageDraw.Draw(canvas)
    cell_x = x0
    for i, (label, value, rank, tone) in enumerate(stats):
        if i:
            draw.line((cell_x, panel_y + 22, cell_x, panel_y + panel_h - 22), fill=(222, 226, 232), width=2)
        cx = cell_x + pad
        draw.text((cx, panel_y + 20), label, font=label_font, fill=MUTED)
        color = WR_HI if tone == "hi" else WR_LO if tone == "lo" else TEXT
        baseline = panel_y + panel_h - 22
        draw.text((cx, baseline), value, font=value_font, fill=color, anchor="ls")
        if rank:
            draw.text((cx + draw.textlength(value, font=value_font) + rank_gap, baseline), rank,
                      font=rank_font, fill=MUTED, anchor="ls")
        cell_x += widths[i]

    # Recommended build: up to 5 items in order, no arrows.
    if item_imgs:
        draw.text((x0, 480), labels.get("build", ""), font=label_font, fill=MUTED)
        tile, gap = 84, 14
        for i, img in enumerate(item_imgs):
            _paste_tile(canvas, img, (x0 + i * (tile + gap), 518), tile, 14)

    return canvas.convert("RGB")


# --------------------------------------------------------------------------- build step

def needs_redraw(entry: dict | None, *, key: str, file_exists: bool) -> bool:
    """Redraw whenever card data actually changed, or the local JPEG is missing."""
    if not file_exists or not isinstance(entry, dict):
        return True
    if entry.get("key") != key:
        return True
    h = str(entry.get("hash") or "")
    return not bool(_VALID_HASH_RE.match(h))


def _load_manifest(manifest_path: Path) -> dict[str, dict]:
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    clean: dict[str, dict] = {}
    for k, v in raw.items():
        if isinstance(k, str) and isinstance(v, dict):
            clean[k] = v
    return clean


def resolve_champion_og_urls(
    root: Path, routes, *, site_url: str, og_base_url: str = "",
) -> dict[tuple[str, str], str]:
    """Read-only fast path for --shell-only: map (slug, lang) -> ?v=<hash> URL from manifest."""
    origin = resolve_og_base_url(site_url, og_base_url)
    if not origin:
        return {}
    manifest = _load_manifest(Path(root) / "champions" / MANIFEST_NAME)
    if not manifest:
        return {}
    urls: dict[tuple[str, str], str] = {}
    for route in routes:
        slug = route["slug"]
        for language, (filename, _name_key, _copy) in LOCALES.items():
            entry = manifest.get(f"{slug}/{filename}")
            if not isinstance(entry, dict):
                continue
            version = str(entry.get("hash") or "")
            if _VALID_HASH_RE.match(version):
                urls[(slug, language)] = f"{origin}/champions/{slug}/{filename}?v={version}"
    return urls


def write_champion_og_cards(
    root: Path,
    routes,
    *,
    api_dir: Path,
    total_games: int | None,
    patch: str,
    site_url: str,
    og_base_url: str = "",
    cards_dir: Path | None = None,
    generate: bool = True,
    fetch: Callable[[str], object] = fetch_image,
) -> tuple[dict[tuple[str, str], str], list[Path]]:
    """Generate/update changed OG cards in ``cards_dir`` and update ``root/champions/og-cards.json``.

    * Never writes JPEG binaries into ``root`` (keeps ``docs/`` and Git history clean).
    * When ``generate=False`` (e.g. ``--shell-only``), reads the manifest in milliseconds
      without rendering or fetching any assets.
    * When an individual card's DDragon asset fails to load, skips that card cleanly so
      its page falls back to the site-wide OG image without aborting the build.
    """
    root, api_dir = Path(root), Path(api_dir)
    if not generate:
        return resolve_champion_og_urls(root, routes, site_url=site_url, og_base_url=og_base_url), []

    origin = resolve_og_base_url(site_url, og_base_url)
    out_dir = Path(cards_dir) if cards_dir is not None else DEFAULT_CARDS_DIR
    try:
        tier = json.loads((api_dir / "tier-list.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return resolve_champion_og_urls(root, routes, site_url=site_url, og_base_url=og_base_url), []

    ranks = champion_ranks(tier.get("champs") or {})
    manifest_path = root / "champions" / MANIFEST_NAME
    manifest = _load_manifest(manifest_path)

    urls: dict[tuple[str, str], str] = {}
    changed = False
    drawn = 0
    skipped_errors = 0

    for route in routes:
        slug = route["slug"]
        try:
            shard = json.loads((api_dir / "champions" / f"{route['cid']}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            shard = {}
        for language, (filename, _name_key, _copy) in LOCALES.items():
            data = card_data(
                route=route, language=language, tier=tier, shard=shard,
                ranks=ranks, total_games=total_games,
            )
            if data is None:
                continue
            mkey = f"{slug}/{filename}"
            key = content_key(data)
            jpg_path = out_dir / "champions" / slug / filename
            entry = manifest.get(mkey)
            if needs_redraw(entry, key=key, file_exists=jpg_path.is_file()):
                try:
                    img = render_card(data, fetch)
                    buf = BytesIO()
                    img.save(buf, "JPEG", quality=84, optimize=True, progressive=True)
                    raw_bytes = buf.getvalue()
                    jpg_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = jpg_path.with_suffix(".tmp")
                    tmp.write_bytes(raw_bytes)
                    tmp.replace(jpg_path)
                    version = hashlib.sha1(raw_bytes).hexdigest()[:10]
                    # Manifest stores ONLY relative key + hashes + patch (never local paths).
                    manifest[mkey] = {"hash": version, "key": key, "patch": str(patch or "")}
                    changed = True
                    drawn += 1
                except (AssetFetchError, OSError, ValueError) as exc:
                    skipped_errors += 1
                    log.warning("[og-cards] fallback to site OG for %s: %s", mkey, exc)
                    continue
            else:
                version = str(entry["hash"])
            if origin:
                urls[(slug, language)] = f"{origin}/champions/{slug}/{filename}?v={version}"

    written: list[Path] = []
    if changed or (manifest and not manifest_path.is_file()):
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=0) + "\n",
            encoding="utf-8",
        )
        written.append(manifest_path)
    elif manifest_path.is_file():
        written.append(manifest_path)

    # Keep Cloudflare Pages _headers in the upload directory.
    if out_dir.is_dir() or drawn > 0:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            headers_path = out_dir / "_headers"
            if not headers_path.is_file() or headers_path.read_text(encoding="utf-8") != _PAGES_HEADERS:
                headers_path.write_text(_PAGES_HEADERS, encoding="utf-8")
        except OSError:
            pass

    if drawn or skipped_errors:
        log.info("[og-cards] drawn=%d skipped=%d total_urls=%d", drawn, skipped_errors, len(urls))
    return urls, written
