"""Render a player's 2026 Mayhem year-in-review cards (9:16, 1080x1920 PNG).

Four cards per player: 總覽 (games, win rate, single-game highs), 我的英雄
(class + top-5 champions), 海克斯 (top-5 augments, best and worst champion+augment
pair) and 冷知識 (hours played, blue/red side, pentakills ...).  The class
badge and the classes-card title share one verdict
(``player_wrapped.pick_role_verdict`` → ``role_badge``), so they never disagree.
Stats come from the live local games.db, read-only; see
``aram_nn.lcu.player_wrapped`` for coverage limits (from 2026-06, captured
games only).

    python scripts/render_player_wrapped.py "名字#TAG" ["名字#TAG" ...] --out <dir>
    python scripts/render_player_wrapped.py "名字#TAG" --json      # stats only

Augment names: retired augments are missing from today's tier-list.json, so
names are merged from tier-list.json history since 2026-06 and cached in
data/cache/player_wrapped_names.json (``--refresh-names`` rebuilds it).
"""
from __future__ import annotations

import argparse
import colorsys
import html
import json
import math
import pathlib
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from aram_nn.lcu import player_wrapped as pw  # noqa: E402
from aram_nn.site.wrapped_cards import badge_label, is_review_item  # noqa: E402
from champion_roles import ROLE_LABELS  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
TEMPLATES = ROOT / "scripts" / "templates"
# Both styles are frosted glass from one template: glass-a = colour field from
# the art + one pass-style card; glass-b = the blurred art itself + separate
# frosted panels.
# glass-a: colours from the champion art; glass-shift: same, but every page moves
# and reorders the colour blobs; hextech: fixed blue/gold, ignores the art.
# hextech: fixed blue/gold; class: a fixed palette per main class.  Both move
# the colour blobs page to page ("shift").
# Blueberry family (BERRY below): fixed purple-blue palettes, the house look.
STYLES = {**{k: "va ber shift" for k in ("blueberry", "dusk", "frost", "ink", "lilac")},
          "hextech": "va hex shift", "class": "va cls shift", "glass-a": "va", "glass-shift": "va shift"}
DEFAULT_STYLES = "lilac"
BERRY = {
    "blueberry": ["#5b3fd1", "#2f63b8", "#181640"],  # 藍莓：紫＋藍
    "dusk": ["#6a3fc8", "#2b7fa8", "#1a1838"],       # 暮色：紫＋湖水藍
    "frost": ["#4f46e5", "#3a8fd0", "#141a3a"],      # 霜藍：靛紫＋冰藍
    "ink": ["#4a2fa8", "#1f3f8a", "#0e0f2a"],        # 墨藍：深紫＋深藍，最沉
    "lilac": ["#7b5ce0", "#5a78d8", "#221a48"],      # 丁香：淡紫＋長春花藍，最亮
}
HEXTECH = ["#0f7f95", "#8a6d2e", "#0d2c4a"]
CLASS_COLOURS = {
    "Mage": ["#5b4bb5", "#2f7fb0", "#1d2350"],
    "Marksman": ["#b0702a", "#7a3b2a", "#2a2030"],
    "Fighter": ["#a63a32", "#6e4a2a", "#2a1a1e"],
    "Tank": ["#3f7a5a", "#5a6b78", "#1a2a26"],
    "Assassin": ["#6a2a5e", "#2a3f6e", "#1a1524"],
    "Support": ["#2f8f8f", "#b07a9a", "#182a32"],
}
# Riot client ARAM mode icon (gamemodeassets/aram/img/icon-victory.png, 400px).
EMBLEM = TEMPLATES / "wrapped_emblem.png"
TEMPLATE = TEMPLATES / "player_wrapped.html"
TIER_LIST = "docs/api/tier-list.json"
_CJK = re.compile(r"[\u3400-\u9fff]")


def primary_checkout() -> pathlib.Path:
    """data/ is gitignored, so a worktree reads it from the primary checkout."""
    common = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    return pathlib.Path(common).parent


# The four Pentakill augments share one icon and one description; only the
# empowered ability differs (Riot stringtable goh_pentakillaug_N_modifier_suffix).
METAL_KEYS = {"3170": "Q", "3171": "W", "3172": "E", "3173": "R"}


def load_names(data_root: pathlib.Path, refresh: bool) -> dict:
    cache = data_root / "data" / "cache" / "player_wrapped_names.json"
    current = json.loads((ROOT / TIER_LIST).read_text(encoding="utf-8"))
    if cache.exists() and not refresh:
        names = json.loads(cache.read_text(encoding="utf-8"))
    else:
        nowin = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        commits = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%h", "--since=2026-06-01", "--", TIER_LIST],
                                 capture_output=True, text=True, check=True, creationflags=nowin).stdout.split()
        augs: dict[str, dict] = {}
        for c in reversed(commits[::15]):  # oldest first so newer names win
            blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{c}:{TIER_LIST}"],
                                  capture_output=True, check=True, creationflags=nowin).stdout
            for k, v in json.loads(blob).get("augs", {}).items():
                augs[k] = {"name": v.get("name_zh") or v.get("name"), "icon": v.get("icon")}
        names = {"augs": augs}
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")
    for k, v in current["augs"].items():
        names["augs"][k] = {"name": v.get("name_zh") or v.get("name"), "icon": v.get("icon")}
    for k, key in METAL_KEYS.items():
        a = names["augs"].get(k)
        if a and a.get("name") and not a["name"].endswith(key):
            names["augs"][k] = {**a, "name": f'{a["name"]} {key}'}
    names["champs"] = current["champs"]
    names["ddv"] = current.get("ddv")
    names["itemLut"] = current.get("itemLut") or {}
    names["itemFamilies"] = current.get("itemFamilies") or {}
    return names


def real_augment(names: dict, aid: str) -> dict | None:
    """Skip ids with no player-facing name (e.g. GoH_..._BlankName placeholders)."""
    a = names["augs"].get(aid)
    return a if a and a.get("name") and _CJK.search(a["name"]) else None


def fetch(url: str, dest: pathlib.Path) -> bool:
    if dest.exists():
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "arammeta-cards"})
        dest.write_bytes(urllib.request.urlopen(req, timeout=30).read())
        return True
    except OSError:
        return False


def pct(x: float) -> str:
    return f"{x * 100:.0f}"


def palette(path: pathlib.Path | None, n: int = 3) -> list[str]:
    """Distinct, readable colours from an image for the blurred background field."""
    from PIL import Image

    fallback = ["#7c3aed", "#c084fc", "#4338ca"]
    try:
        im = Image.open(path).convert("RGB").resize((96, 96))
    except (OSError, TypeError, AttributeError):
        return fallback
    q = im.quantize(colors=10, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    scored = []
    for count, idx in q.getcolors():
        r, g, b = (c / 255 for c in pal[idx * 3: idx * 3 + 3])
        h, light, sat = colorsys.rgb_to_hls(r, g, b)
        scored.append((count * (0.25 + sat) * (0.3 + min(light, 1 - light)), h, sat))
    picks: list[tuple[float, float]] = []
    for _, h, sat in sorted(scored, reverse=True):
        if all(min(abs(h - ph), 1 - abs(h - ph)) > 0.06 for ph, _ in picks):
            picks.append((h, sat))
        if len(picks) == n:
            break
    out = []
    for h, sat in picks:
        r, g, b = colorsys.hls_to_rgb(h, 0.46, min(max(sat, 0.5), 0.8))
        out.append("#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255)))
    return (out + fallback)[:n]


def champ_tile(alias: str, ddv: str, img: pathlib.Path) -> pathlib.Path:
    """380px square tile; falls back to the 120px icon."""
    tile = img / f"{alias}_tile.jpg"
    if fetch(f"https://ddragon.leagueoflegends.com/cdn/img/champion/tiles/{alias}_0.jpg", tile):
        return tile
    icon = img / f"{alias}.png"
    fetch(f"https://ddragon.leagueoflegends.com/cdn/{ddv}/img/champion/{alias}.png", icon)
    return icon


WEEKDAYS = ["禮拜一", "禮拜二", "禮拜三", "禮拜四", "禮拜五", "禮拜六", "禮拜天"]


def hour_label(h: int) -> str:
    part = "凌晨" if h < 6 else "早上" if h < 12 else "下午" if h < 18 else "晚上"
    return f"{part} {h % 12 or 12} 點"


def name_size(name: str, width: float = 700, cap: int = 104) -> int:
    est = sum(1.0 if ord(ch) > 0x2E80 else 0.6 for ch in name) or 1
    return int(min(cap, width / est))


def champ_win_edge(stats: pw.WrappedStats, champs: dict, *, min_games: int = 8, prior: int = 5,
                   min_pp: float = 0.10) -> dict | None:
    """Champion this player wins with most above everyone else's win rate on it.

    Ranked on a shrunk win rate (``prior`` games at the population rate) so a
    lucky 8-0 does not beat a solid 30-10; the population rate is tier-list
    ``rawWr`` (current patch), so this is a rough reference.
    """
    best = None
    for c in stats.champions:
        pop = (champs.get(c["champion_id"]) or {}).get("rawWr")
        if not pop or c["games"] < min_games:
            continue
        gap = (c["wins"] + prior * pop) / (c["games"] + prior) - pop
        if gap >= min_pp and (best is None or gap > best["gap"]):
            best = {"champion_id": c["champion_id"], "wr": c["win_rate"], "pop": pop, "gap": gap}
    return best


def class_icon_masks() -> dict[str, str]:
    """Role -> data URI of the site's class icon (one source: site.css)."""
    css = (TEMPLATES / "site.css").read_text(encoding="utf-8")
    return {m.group(1).capitalize(): m.group(2)
            for m in re.finditer(r'\.role-seg-(\w+) \{ --role-mask: url\("(data:image/png;base64,[^"]+)"\)', css)}


def item_icon(iid: str, ddv: str, img: pathlib.Path) -> pathlib.Path | None:
    """Mayhem variants (e.g. 126697) share art with the base item (6697)."""
    for cand in dict.fromkeys([iid, iid[-4:]]):
        dest = img / f"item_{cand}.png"
        if fetch(f"https://ddragon.leagueoflegends.com/cdn/{ddv}/img/item/{cand}.png", dest):
            return dest
    return None


MULTI_WORDS = {2: "雙殺", 3: "三殺", 4: "四殺", 5: "五殺"}
# Highlight sentence: first metric (in this order) at 1.3x the champion's
# average wins, so kills/damage beat a big heal number.  Tank and heal only
# count for classes whose job they are.
REVIEW_METRICS = ("kills", "dmg", "assists", "cc", "tank", "heal")
REVIEW_ROLE_ONLY = {"tank": {"Tank", "Fighter", "Support"}, "heal": {"Support"}}


def score_pill(rating: float) -> str:
    """'評分 9.8 / 10', plus '前 N%' for 8+ (N from the rating curve)."""
    xs, ys = zip(*pw.RATING_CURVE)
    top = ""
    if rating >= 8:
        frac = 1 - float(__import__("numpy").interp(rating, ys, xs))
        top = f'<span class="tp">前 {max(1, math.ceil(round(frac * 100, 6)))}%</span>'
    return f'<div class="score">評分 <b class="num">{rating:.1f}</b><span class="of"> / 10</span>{top}</div>'


def review_card(g: dict | None, meta: dict, names: dict, champ_ref: dict, img: pathlib.Path,
                min_ref_games: int = 30) -> str:
    """Post-game box for one game: result, damage, line, build, augments, and
    the stat it beat the same-champion population on by the most."""
    if not g:
        return ""
    ddv = names["ddv"]
    res = '<span class="res win">勝利</span>' if g["win"] else '<span class="res loss">落敗</span>'
    when = datetime.fromtimestamp(g["created_ms"] / 1000).strftime("%Y/%m/%d")
    head = ('<div class="rtop"><div class="rlab">本命代表戰</div>'
            + (score_pill(g["rating"]) if g.get("rating") is not None else "")
            + f'</div><div class="rmeta">{res}<span>{g["seconds"] // 60}:{g["seconds"] % 60:02d}</span><span>{when}</span></div>')
    cells = [("KDA", f'{g["kills"]}/{g["deaths"]}/{g["assists"]}')]
    if g.get("tank") is not None:
        cells.append(("承受傷害", f'{g["tank"]:,}'))
    if g.get("heal"):
        cells.append(("補血", f'{g["heal"]:,}'))
    if g.get("multi", 0) >= 2:
        cells.append(("最大連殺", MULTI_WORDS[g["multi"]]))
    cells = cells[:4]
    stats_html = (f'<div class="rstats" style="grid-template-columns:repeat({len(cells)},auto)">'
                  + "".join(f'<div><div class="v num">{v}</div><div class="k">{k}</div></div>' for k, v in cells) + '</div>')
    # 2200xx (Mayhem consumables) and Poro-Snax / rune biscuits are not build items.
    items = [item_icon(str(i), ddv, img) for i in g.get("items") or [] if is_review_item(i)]
    augs = [real_augment(names, a) for a in g.get("augments") or []]
    kit = "".join(f'<img src="{p.as_uri()}">' for p in items if p)
    kit_a = "".join(f'<img class="a" src="{(ROOT / "docs" / m["icon"]).as_uri()}">' for m in augs if m and m.get("icon"))
    cmp_html = ""
    ref, pm = champ_ref.get(g["champion_id"]), g.get("per_minute")
    role = (meta.get("tags") or [""])[0]
    if g.get("multi", 0) >= 4:
        cmp_html = f'<div class="rcmp">這場拿下<b>{MULTI_WORDS[g["multi"]]}</b></div>'
    elif ref and pm and ref[0] >= min_ref_games:
        ratios = {key: pm[i] / ref[1 + i] for i, key in enumerate(pw.EDGE_KEYS)
                  if key in REVIEW_METRICS and ref[1 + i] > 0
                  and role in REVIEW_ROLE_ONLY.get(key, {role})}
        best = next(((ratios[k], k) for k in REVIEW_METRICS if ratios.get(k, 0) >= 1.3), None) \
            or max(((v, k) for k, v in ratios.items()), default=None)
        if best and best[0] >= 1.1:
            word, who = pw.EDGE_WORDS[best[1]], html.escape(meta["name"])
            cmp_html = (f'<div class="rcmp">這場的{word}是一般{who}玩家的 <b>{best[0]:.1f} 倍</b></div>' if best[0] >= 1.5
                        else f'<div class="rcmp">這場的{word}比一般{who}玩家高 <b>{(best[0] - 1) * 100:.0f}%</b></div>')
    return (f'<div class="review">{head}'
            f'<div class="rbig"><div class="v num">{g["damage"]:,}</div><div class="k">對英雄傷害</div></div>'
            f'{stats_html}<div class="rkit">{kit}</div>'
            + (f'<div class="rkit">{kit_a}</div>' if kit_a else "")
            + f'{cmp_html}</div>')


def render(stats: pw.WrappedStats, names: dict, percentile: float | None,
           out: pathlib.Path, slug: str, style: str = "glass-a", champ_ref: dict | None = None,
           pool_ref: dict | None = None, everyone_blue: float | None = None,
           badge_ref: dict | None = None, class_wr: dict | None = None,
           emblem: str = "original") -> list[pathlib.Path]:
    img = out / "img"
    img.mkdir(parents=True, exist_ok=True)
    champs, ddv = names["champs"], names["ddv"]
    # 職業卡標題與頭像徽章共用同一個 verdict，避免同一人被說成兩種職業
    class_rows, _ = pw.class_breakdown(stats.champions, champs, class_wr=class_wr)
    verdict = pw.pick_role_verdict(class_rows, pw.everyone_role_share(champs), class_wr)
    rbadge = pw.role_badge(verdict, class_rows)
    top = [c for c in stats.champions if c["champion_id"] in champs][:5]
    c1 = top[0]
    c1_meta = champs[c1["champion_id"]]
    splash = img / f"{c1_meta['alias']}_splash.jpg"
    fetch(f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/{c1_meta['alias']}_0.jpg", splash)
    tiles = {c["champion_id"]: champ_tile(champs[c["champion_id"]]["alias"], ddv, img) for c in top}

    augs = [(a, real_augment(names, a["augment_id"])) for a in stats.augments]
    augs = [(a, m, ROOT / "docs" / m["icon"]) for a, m in augs if m and m.get("icon")][:5]
    a1 = augs[0] if augs else None

    name, _, tag = stats.riot_id.partition("#")

    def role_zh(r: str) -> str:
        return ROLE_LABELS.get(r, {}).get("zh", r)

    # 職業頁的主句與一句佐證
    class_fact = ""
    badge = (
        pw.pick_badge(pw.player_badge_stats(stats, badge_ref, pool_ref=pool_ref), badge_ref)
        or pw.pick_fallback_badge(stats, champs)
    )
    pool = len(champs)
    played = len({c["champion_id"] for c in stats.champions if c["champion_id"] in champs})
    missing = [champs[k]["name"] for k in champs if k not in {c["champion_id"] for c in stats.champions}]
    if badge:
        class_fact = re.sub(r"(\d+%)", r"<b>\1</b>", html.escape(badge["text"]))
    elif (cw := champ_win_edge(stats, champs)):
        class_fact = (f'你的{html.escape(champs[cw["champion_id"]]["name"])}勝率 <b>{cw["wr"] * 100:.0f}%</b>，'
                      f'其他人只有 <b>{cw["pop"] * 100:.0f}%</b>')
    elif 0 < len(missing) <= 3:
        class_fact = f'全部英雄裡，你只剩 <b>{"、".join(html.escape(m) for m in missing)}</b> 沒玩過'
    elif (pe := pw.champ_pool_edge(stats.games, played, pool_ref)) and pe["edge"] >= 0.01:
        class_fact = f'你玩過 <b>{played}</b> 隻英雄，比其他人多 <b>{pe["edge"] * 100:.0f}%</b>'
    else:
        class_fact = f'你玩過 <b>{played}</b> 隻不同英雄（共 {pool} 隻）'

    def mini(game: dict | None) -> tuple[str, str]:
        meta = champs.get(str((game or {}).get("champion_id"))) or {}
        if not meta:
            return "", ""
        return html.escape(meta["name"]), champ_tile(meta["alias"], ddv, img).as_uri()

    bk = stats.best_rated or {}
    def combo_html(c: dict | None, good: bool) -> str:
        aug_m = real_augment(names, c["augment_id"]) if c else None
        ch = champs.get(c["champion_id"]) if c else None
        if not (c and aug_m and ch and aug_m.get("icon")):
            return ""
        n, w = c["games"], c["wins"]
        line = (f"{n} 場全勝" if w == n else f"{n} 場全敗" if w == 0
                else f'{n} 場贏 {w} 場・勝率 {c["win_rate"] * 100:.0f}%')
        label = ("不敗組合" if w == n else "最強組合") if good else "別再選了"
        return (f'<div class="combo {"good" if good else "bad"}"><div class="pair">'
                f'<img src="{champ_tile(ch["alias"], ddv, img).as_uri()}"><span>+</span>'
                f'<img src="{(ROOT / "docs" / aug_m["icon"]).as_uri()}"></div>'
                f'<div><div class="lab">{label}</div><div class="t"><b>{html.escape(ch["name"])}</b> 搭配 '
                f'<b>{html.escape(aug_m["name"])}</b></div><div class="s">{line}</div></div></div>')

    def pair_html() -> str:
        for c in stats.aug_pairs:
            ms = [real_augment(names, a) for a in c["augments"]]
            if not all(m and m.get("icon") for m in ms) or c["win_rate"] <= stats.wins / max(stats.games, 1):
                continue
            n, w = c["games"], c["wins"]
            line = f"{n} 場全勝" if w == n else f'{n} 場贏 {w} 場・勝率 {c["win_rate"] * 100:.0f}%'
            imgs = '<span>+</span>'.join(f'<img src="{(ROOT / "docs" / m["icon"]).as_uri()}">' for m in ms)
            return (f'<div class="combo good"><div class="pair">{imgs}</div>'
                    f'<div><div class="lab">最強海克斯組合</div><div class="t"><b>{html.escape(ms[0]["name"])}</b> 搭配 '
                    f'<b>{html.escape(ms[1]["name"])}</b></div><div class="s">{line}</div></div></div>')
        return ""

    combos_html = combo_html(stats.best_combo, True) + pair_html() + combo_html(stats.worst_combo, False)

    def high(label: str, game: dict | None, val: str, sub: str = "") -> tuple[str, str]:
        nm, tile = mini(game)
        return label, (f'<div class="best"><img src="{tile}"><div><div class="v num">{val}</div>'
                       f'<div class="c">{nm}{sub}</div></div></div>')

    def class_high() -> tuple[str, str]:
        """First tile follows the play class: tanks show damage absorbed,
        supports healing, everyone else (fighters included) damage dealt."""
        role = (rbadge or {}).get("role")
        if role == "Tank" and stats.best_tank:
            return high("最高承受傷害", stats.best_tank, f"{stats.best_tank['value']:,}")
        return high("最高輸出", stats.best_damage, f"{(stats.best_damage or {}).get('damage', 0):,}")

    tiles_ = [
        class_high(),
        high("年度最高分", stats.best_rated, f"{bk.get('rating', 0):.1f}<small> / 10</small>",
             f" · {bk.get('kills', 0)}/{bk.get('deaths', 0)}/{bk.get('assists', 0)}"),
    ]
    stat_panels = "".join(f'<div class="panel"><div class="k">{k}</div>{v}</div>' for k, v in tiles_)

    # 第一頁：最常玩的英雄、裝備、隊友
    def fi(src: str, name_: str, sub: str) -> str:
        return (f'<div class="fi"><img src="{src}"><div><div class="n">{html.escape(name_)}</div>'
                f'<div class="c">{sub}</div></div></div>')
    blocks = [("最常玩的英雄", '<div class="fr">' + "".join(
        fi(tiles[c["champion_id"]].as_uri(), champs[c["champion_id"]]["name"],
           f'{c["games"]} 場</div><div class="c">勝率 {pct(c["win_rate"])}%') for c in top[:3]) + '</div>')]
    def duo_tag(i: int, d: dict) -> str:
        """Few games -> 新朋友; win rate together vs the player's own -> 上分搭檔 /
        快樂送分組; the most-played duo -> 形影不離; otherwise 老戰友."""
        gap = d["win_rate"] - stats.win_rate
        if d["games"] < 10:
            tag, up = "新朋友", False
        elif gap >= 0.03:
            tag, up = "上分搭檔", True
        elif gap <= -0.03:
            tag, up = "快樂送分組", False
        elif i == 1:
            tag, up = "形影不離", True
        else:
            tag, up = "老戰友", False
        return f'<div class="rel{" up" if up else ""}">{tag}</div>'

    def duo_face(d: dict) -> str:
        """Teammate's main class in games with the player -> its representative champion."""
        meta = champs.get(str(d.get("champion_id")))
        return (f'<img class="df" src="{champ_tile(meta["alias"], ddv, img).as_uri()}">' if meta
                else '<i class="df"></i>')

    duo_rows = "".join(
        f'<div class="drow"><div class="dr num">{i}</div>{duo_face(d)}'
        f'<div class="dn">{html.escape(d["riot_id"].partition("#")[0])}<small>#{html.escape(d["riot_id"].partition("#")[2])}</small></div>{duo_tag(i, d)}'
        f'<div class="dg num">{d["games"]}<small> 場</small></div>'
        f'<div class="dw num"><small>勝率 </small>{pct(d["win_rate"])}<small>%</small></div></div>'
        for i, d in enumerate(stats.duos[:3], 1))
    blocks.append(("最常一起玩的隊友", duo_rows or
                   '<div class="solo">你是獨行玩家</div><div class="c">誰懂單排的快樂？</div>'))
    p1_plain = "".join(f'<div class="p1"><div class="k">{k}</div>{v}</div>' for k, v in blocks)
    more = (f'<div class="more">比 <b>{pct(percentile)}%</b> 的人還多</div>' if percentile is not None else "")

    # 冷知識
    tv = stats.trivia or {}
    hours = stats.seconds_played / 3600
    hours_note = (f"等於 <b>{hours / 24:.0f}</b> 天不吃不睡" if hours >= 48
                  else f"夠看完 <b>{hours / 2:.0f}</b> 部電影")
    sides_html = ""
    sd = tv.get("side") or {}
    if sd:
        (bg, bw), (rg, rw) = sd["blue"], sd["red"]
        bwr, rwr = (bw / bg if bg else 0), (rw / rg if rg else 0)
        base = (2 * everyone_blue - 1) if everyone_blue is not None else 0.0
        verdict = pw.side_verdict((bg, bw), (rg, rw), everyone_blue)
        note = {"兩邊都強": "紅藍兩邊都強", "blue": "你一到藍方就醒了",
                "red": "你紅方表現特別神", "same": "藍方勝率本來就比較高"}.get(verdict, "")
        sides_html = (f'<div class="panel sides"><div class="k">紅藍方勝率</div>'
                      f'<div class="row"><span class="v blue">藍方</span><span class="v num blue">{pct(bwr)}<small>% · {bg} 場</small></span></div>'
                      f'<div class="row"><span class="v red">紅方</span><span class="v num red">{pct(rwr)}<small>% · {rg} 場</small></span></div>'
                      f'<div class="note">{note}</div></div>')
    facts: list[tuple[str, str, str]] = []
    if tv.get("pentas"):
        facts.append(("五殺", f'{tv["pentas"]}<small> 次</small>', "整隊被你一個人收掉"))
    elif tv.get("quadras"):
        facts.append(("四殺", f'{tv["quadras"]}<small> 次</small>', "差一隻就五殺"))
    if (lg := tv.get("longest")):
        nm, _ = mini(lg)
        facts.append(("最長的一場", f'{lg["seconds"] // 60}<small> 分 </small>{lg["seconds"] % 60:02d}<small> 秒</small>',
                      f'{nm} · {"贏了" if lg["win"] else "輸了"}'))
    if (bw_ := stats.busiest_weekday):
        facts.append(("最常玩的日子", WEEKDAYS[bw_["weekday"]], f'{bw_["games"]:,} 場'))
    if (bh := stats.busiest_hour):
        facts.append(("最常玩的時間", hour_label(bh["hour"]), f'{bh["games"]:,} 場'))
    if tv.get("first_bloods"):
        facts.append(("拿下第一滴血", f'{tv["first_bloods"]:,}<small> 次</small>', "開場就見血"))
    if tv.get("kills"):
        facts.append(("總擊殺", f'{tv["kills"]:,}', f'陣亡 {tv.get("deaths", 0):,} 次'))
    trivia_html = "".join(f'<div class="panel"><div class="k">{k}</div><div class="v num">{v}</div><div class="s">{t}</div></div>'
                          for k, v, t in facts[:6])

    # 職業：每個職業的場次、勝率、前三名英雄，與稱號判決（verdict 已在開頭算好）
    if verdict:
        v_kind, v_role, v_row, v_ratio = verdict["kind"], verdict["role"], verdict["row"], verdict["ratio"]
        rname = role_zh(v_role)
        if v_kind == "top":
            classes_title = f"你是頂尖{rname}玩家"
            if v_ratio >= 1.2:
                classes_fact = f'{rname}佔你 <b>{pct(v_row["share"])}%</b> 的場次，是一般人的 <b>{v_ratio:.1f} 倍</b>'
            else:
                classes_fact = f'{rname}佔你 <b>{pct(v_row["share"])}%</b> 的場次'
        elif v_kind == "hidden":
            classes_title = f"你是隱藏的{rname}玩家"
            classes_fact = f'{rname}只佔你 <b>{pct(v_row["share"])}%</b> 的場次，勝率卻有 <b>{pct(v_row["win_rate"])}%</b>'
        elif v_kind == "play_more":
            classes_title = f"你應該多玩{rname}"
            classes_fact = f'{rname}佔你 <b>{pct(v_row["share"])}%</b> 的場次，勝率高達 <b>{pct(v_row["win_rate"])}%</b>'
        elif v_kind == "loyal":
            classes_title = f"你是死忠{rname}玩家"
            classes_fact = f'{rname}佔你 <b>{pct(v_row["share"])}%</b> 的場次，是一般人的 <b>{v_ratio:.1f} 倍</b>'
        elif v_kind == "allrounder":
            classes_title = "你是全能玩家"
            classes_fact = "你會根據陣容，選出最適合的英雄！"
        else:
            classes_title = f"你最常玩{rname}"
            classes_fact = f'佔你 <b>{pct(v_row["share"])}%</b> 的場次'
    else:
        classes_title = classes_fact = ""
    masks = class_icon_masks()
    top_share = max((r["share"] for r in class_rows), default=1) or 1
    open_role = verdict["role"] if verdict else None

    def class_row(r: dict) -> str:
        is_open = r["role"] == open_role
        row = (f'<div class="crow">'
               f'<div class="cn"><i class="ci" style="--m:url(\'{masks.get(r["role"], "")}\')"></i>{role_zh(r["role"])}</div>'
               f'<div class="cg"><div class="v num">{r["games"]}<small> 場</small></div>'
               f'<div class="bar"><i style="width:{r["share"] / top_share * 100:.1f}%"></i></div></div>'
               f'<div class="cw num">{pct(r["win_rate"])}<small>%</small></div>'
               f'<div class="cc">' + ("" if is_open else "".join(
                   f'<img src="{champ_tile(champs[c["champion_id"]]["alias"], ddv, img).as_uri()}">'
                   for c in r["champions"] if c["champion_id"] in champs)) + '</div></div>')
        if not is_open:
            return row
        # Champions with 3+ games get name and numbers (up to 4); with fewer than
        # 4 of those, one row of icons shows the rest.
        known = [c for c in r["all_champions"] if c["champion_id"] in champs]
        full = [c for c in known if c["games"] >= 3][:4]
        detail = "".join(
            fi(champ_tile(champs[c["champion_id"]]["alias"], ddv, img).as_uri(), champs[c["champion_id"]]["name"],
               f'{c["games"]} 場 · 勝率 {pct(c["win_rate"])}%') for c in full)
        rest = [c for c in known if c not in full][:9]
        if rest and len(full) < 4:
            detail += '<div class="cicons">' + "".join(
                f'<img src="{champ_tile(champs[c["champion_id"]]["alias"], ddv, img).as_uri()}">' for c in rest) + '</div>'
        return f'<div class="copen">{row}<div class="cdet">{detail}</div></div>'

    classes_html = "".join(class_row(r) for r in class_rows)

    persona = f'<div class="persona">{html.escape(badge["title"])}</div>' if badge else ""
    # 職業徽章掛在頭像下緣（樣式在 player_wrapped.html .rbadge）
    role_badge = ""
    if rbadge:
        icon = "" if rbadge["kind"] == "allrounder" else f'<i style="--m:url({masks.get(rbadge["role"], "")})"></i>'
        role_badge = (f'<span class="rbadge"><span><span><span>{icon}'
                      f'<b>{badge_label(rbadge)}</b></span></span></span></span>')

    review_html = review_card(stats.fav_best_game, c1_meta, names, champ_ref or {}, img)
    aug_rest = "".join(
        f'<div class="cell panel"><img src="{icon.as_uri()}"><div><div class="rank">#{i}</div>'
        f'<div class="n">{html.escape(m["name"])}</div><div class="s">{a["games"]} 次 · 勝率 {pct(a["win_rate"])}%</div></div></div>'
        for i, (a, m, icon) in enumerate(augs[1:], 2))

    fields = {
        "{{NAME}}": html.escape(name),
        "{{NAME_SIZE}}": str(name_size(name)),
        "{{TAG}}": html.escape(tag),
        "{{AVATAR}}": tiles[c1["champion_id"]].as_uri(),
        "{{CLASS_CHIP}}": persona,
        "{{GAMES}}": f"{stats.games:,}",
        "{{WR}}": pct(stats.win_rate),
        "{{C1_NAME}}": html.escape(c1_meta["name"]),
        "{{C1_GAMES}}": str(c1["games"]),
        "{{C1_WR}}": pct(c1["win_rate"]),
        "{{REVIEW}}": review_html,
        "{{HIGHLIGHTS}}": stat_panels,
        "{{AUG}}": html.escape(a1[1]["name"]) if a1 else "",
        "{{AUG_ICON}}": a1[2].as_uri() if a1 else "",
        "{{AUG_GAMES}}": str(a1[0]["games"]) if a1 else "0",
        "{{AUG_WR}}": pct(a1[0]["win_rate"]) if a1 else "0",
        "{{AUG_REST}}": aug_rest,
        "{{HOURS}}": f"{stats.seconds_played / 3600:,.0f}",
        "{{EDGE_LINE}}": f'<div class="edge">{class_fact}</div>' if class_fact else "",
        "{{ROLE_BADGE}}": role_badge,
        "{{SCOPE}}": "",  # 收錄範圍改寫在搜尋頁（wrapped_search.html .note），卡片不放
        "{{MORE}}": more,
        "{{P1_PLAIN}}": p1_plain,
        "{{EMBLEM}}": EMBLEM.as_uri(),
        "{{COMBOS}}": combos_html,
        "{{HOURS_NOTE}}": hours_note,
        "{{SIDES}}": sides_html,
        "{{TRIVIA}}": trivia_html,
        "{{VARIANT}}": STYLES[style] + (" mono" if emblem == "mono" else ""),
        "{{CLASSES_TITLE}}": classes_title,
        "{{CLASSES_FACT}}": classes_fact,
        "{{CLASSES}}": classes_html,
    }
    tpl = TEMPLATE.read_text(encoding="utf-8")
    for k, v in fields.items():
        tpl = tpl.replace(k, v)
    cards = [("profile", splash), ("hero", splash)]
    if class_rows:
        cards.append(("classes", splash))
    if a1:
        cards.append(("aug", splash))
    cards.append(("trivia", splash))
    colour_role = rbadge["role"] if rbadge else None
    pngs = []
    for card, art in cards:
        if style == "hextech":
            c = HEXTECH
        elif style in BERRY:
            c = BERRY[style]
        elif style == "class":
            c = CLASS_COLOURS.get(colour_role, HEXTECH)
        else:
            c = palette(art)
        page_html = (tpl.replace("{{CARD}}", card).replace("{{ART}}", art.as_uri())
                     .replace("{{C1}}", c[0]).replace("{{C2}}", c[1]).replace("{{C3}}", c[2]))
        page = out / f"{slug}-{style}-{card}.html"
        page.write_text(page_html, encoding="utf-8")
        png = out / f"{slug}-{style}-{card}.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--window-size=1080,1920",
                        "--virtual-time-budget=8000", f"--screenshot={png}", page.as_uri()],
                       check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        pngs.append(png)
    return pngs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("riot_ids", nargs="+", help='"名字#TAG"')
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("outputs/player_wrapped"))
    ap.add_argument("--json", action="store_true", help="print stats as JSON, no images")
    ap.add_argument("--no-percentile", action="store_true", help="skip the all-player comparison (first build ~8 min, then cached 24h)")
    ap.add_argument("--refresh-names", action="store_true")
    ap.add_argument("--emblem", choices=("original", "mono"), default="original",
                    help="header icon in its own colours, or desaturated")
    ap.add_argument("--style", default=DEFAULT_STYLES, help=f"comma list of {', '.join(STYLES)}, or all")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    styles = list(STYLES) if args.style == "all" else [s.strip() for s in args.style.split(",")]
    if bad := [s for s in styles if s not in STYLES]:
        ap.error(f"unknown --style {bad}; choose from {STYLES}")

    data_root = primary_checkout()
    con = pw.connect_readonly(data_root / "data" / "lcu" / "games.db")
    names = load_names(data_root, args.refresh_names)
    hist = None
    if not args.no_percentile:
        hist = pw.games_histogram(con, data_root / "data" / "cache" / "player_wrapped_games_hist.json", pw.DEFAULT_SINCE_MS)
    patch_len = pw.patch_length_means(con, data_root / "data" / "cache" / "player_wrapped_patch_len.json")
    tier_augs = json.loads((data_root / "docs" / "api" / "tier-list.json").read_text(encoding="utf-8")).get("augs") or {}
    role_ref = pw.role_share_distribution(con, data_root / "data" / "cache" / "player_wrapped_role_dist.json",
                                           names["champs"], prismatic=frozenset(pw.prismatic_augments(tier_augs)),
                                           patch_len=patch_len)
    pool_ref = pw.champ_pool_reference(str(data_root / "data" / "ratings" / "participants__q2400__*.parquet"),
                                       data_root / "data" / "cache" / "player_wrapped_champ_pool.json")
    everyone_blue = pw.blue_win_rate(con, data_root / "data" / "cache" / "player_wrapped_blue_wr.json")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    status = 0
    for rid in args.riot_ids:
        t0 = time.time()
        try:
            resolved = pw.resolve_riot_id(con, rid, players_glob=str(data_root / "data" / "ratings" / "players__q2400__*.parquet"))
        except (pw.PlayerNotFound, ValueError) as exc:
            print(f"[找不到] {rid}: {exc}", file=sys.stderr)
            status = 1
            continue
        stats = pw.compute_wrapped(con, resolved, champ_meta=names["champs"], rating=role_ref["rating"],
                                   patch_len=patch_len)
        if not stats.games:
            print(f"[沒有收錄對局] {rid}", file=sys.stderr)
            status = 1
            continue
        percentile = pw.percentile_from_hist(hist, stats.games) if hist else None
        class_wr = {t: m["win_rate"] for t, m in role_ref["metrics"].items() if "win_rate" in m}
        if args.json:
            d = stats.to_dict()
            d["games_percentile"] = percentile
            rows, _ = pw.class_breakdown(stats.champions, names["champs"], class_wr=class_wr)
            v = pw.pick_role_verdict(rows, pw.everyone_role_share(names["champs"]), class_wr)
            d["role_verdict"] = {k: v[k] for k in ("kind", "role", "ratio", "score")} if v else None
            d["role_badge"] = pw.role_badge(v, rows)
            print(json.dumps(d, ensure_ascii=False, indent=1))
            continue
        slug = re.sub(r"[^\w-]+", "_", stats.riot_id)
        pngs = [p for st in styles for p in render(stats, names, percentile, out, slug, st, role_ref["champ"], pool_ref,
                                                    everyone_blue, role_ref.get("badges"), class_wr, args.emblem)]
        print(f"{stats.riot_id}: {stats.games} 場, {time.time() - t0:.1f}s -> " + ", ".join(str(p) for p in pngs))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
