"""Shared card-payload builder and scoped CSS extractor for Mayhem Wrapped."""

from __future__ import annotations

import html
import math
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from aram_nn.lcu import player_wrapped as pw

STYLES: dict[str, str] = {
    **{k: "va ber shift" for k in ("blueberry", "dusk", "frost", "ink", "lilac")},
    "hextech": "va hex shift",
    "class": "va cls shift",
    "glass-a": "va",
    "glass-shift": "va shift",
}
DEFAULT_STYLE = "lilac"

BERRY: dict[str, list[str]] = {
    "blueberry": ["#5b3fd1", "#2f63b8", "#181640"],
    "dusk": ["#6a3fc8", "#2b7fa8", "#1a1838"],
    "frost": ["#4f46e5", "#3a8fd0", "#141a3a"],
    "ink": ["#4a2fa8", "#1f3f8a", "#0e0f2a"],
    "lilac": ["#7b5ce0", "#5a78d8", "#221a48"],
}
HEXTECH: list[str] = ["#0f7f95", "#8a6d2e", "#0d2c4a"]
CLASS_COLOURS: dict[str, list[str]] = {
    "Mage": ["#5b4bb5", "#2f7fb0", "#1d2350"],
    "Marksman": ["#b0702a", "#7a3b2a", "#2a2030"],
    "Fighter": ["#a63a32", "#6e4a2a", "#2a1a1e"],
    "Tank": ["#3f7a5a", "#5a6b78", "#1a2a26"],
    "Assassin": ["#6a2a5e", "#2a3f6e", "#1a1524"],
    "Support": ["#2f8f8f", "#b07a9a", "#182a32"],
}
ROLE_LABELS_ZH: dict[str, str] = {
    "Assassin": "刺客",
    "Fighter": "戰士",
    "Mage": "法師",
    "Marksman": "射手",
    "Support": "輔助",
    "Tank": "坦克",
}

WEEKDAYS = ["禮拜一", "禮拜二", "禮拜三", "禮拜四", "禮拜五", "禮拜六", "禮拜天"]
MULTI_WORDS = {2: "雙殺", 3: "三殺", 4: "四殺", 5: "五殺"}
REVIEW_METRICS = ("kills", "dmg", "assists", "cc", "tank", "heal")
REVIEW_ROLE_ONLY = {"tank": {"Tank", "Fighter", "Support"}, "heal": {"Support"}}
METAL_KEYS = {"3170": "Q", "3171": "W", "3172": "E", "3173": "R"}
REVIEW_SKIP_ITEMS = {"2052", "2010"}  # Poro-Snax (普羅點心) & rune Biscuit
_CJK = re.compile(r"[\u3400-\u9fff]")


def is_review_item(item_id: Any) -> bool:
    """Return True if *item_id* is a build item shown in the review-card kit."""
    sid = str(item_id)
    if sid.startswith("2200"):
        return False
    base = sid[-4:] if len(sid) > 4 else sid
    return base not in REVIEW_SKIP_ITEMS


class WrappedNotEnoughGames(LookupError):
    """Raised when a player has no usable wrapped games/champions."""


def _pct(x: float) -> str:
    return f"{x * 100:.0f}"


def _rank_pct(x: float) -> str:
    """"Share of players you beat": rounded down so it never reads 100%,
    with up to two decimals above 99% (99.995% -> 99.99, 99.52% -> 99.52)."""
    x = min(x, 0.9999)
    basis = 10_000 if x >= 0.99 else 100
    v = math.floor(x * basis + 1e-9) / basis * 100
    return f"{v:.2f}".rstrip("0").rstrip(".") if x >= 0.99 else f"{v:.0f}"


def _hour_label(h: int) -> str:
    part = "凌晨" if h < 6 else "早上" if h < 12 else "下午" if h < 18 else "晚上"
    return f"{part} {h % 12 or 12} 點"


def _name_size(name: str, width: float = 700, cap: int = 104) -> int:
    est = sum(1.0 if ord(ch) > 0x2E80 else 0.6 for ch in name) or 1
    return int(min(cap, width / est))


def _role_zh(role: str) -> str:
    return ROLE_LABELS_ZH.get(role, role)


def badge_label(rbadge: dict[str, str]) -> str:
    """Profile badge text for ``player_wrapped.role_badge`` output."""
    if rbadge["kind"] == "allrounder":
        return "全能玩家"
    if rbadge["kind"] == "hidden":
        return f'隱藏{_role_zh(rbadge["role"])}'
    return f'{_role_zh(rbadge["role"])}玩家'


def real_augment(names: dict[str, Any], aid: str) -> dict[str, Any] | None:
    """Return augment metadata if it has a player-facing CJK name."""
    a = (names.get("augs") or {}).get(aid)
    return a if a and a.get("name") and _CJK.search(a["name"]) else None


def class_icon_masks(site_css_path: Path) -> dict[str, str]:
    """Extract inline role icon data URIs from ``site.css``."""
    css = site_css_path.read_text(encoding="utf-8")
    return {
        m.group(1).capitalize(): m.group(2)
        for m in re.finditer(r'\.role-seg-(\w+) \{ --role-mask: url\("(data:image/png;base64,[^"]+)"\)', css)
    }


def extract_card_css(template_path: Path) -> str:
    """Extract ``player_wrapped.html`` CSS and scope every selector under ``.wcard``."""
    raw = template_path.read_text(encoding="utf-8")
    m = re.search(r"<style>(.*?)</style>", raw, re.S)
    if not m:
        return ""
    css = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    out: list[str] = []
    i = 0
    n = len(css)
    while i < n:
        brace = css.find("{", i)
        if brace < 0:
            break
        sel_block = css[i:brace].strip()
        end = css.find("}", brace + 1)
        if end < 0:
            break
        body = css[brace + 1:end].strip()
        i = end + 1
        if not sel_block or not body:
            continue
        scoped: list[str] = []
        for raw_sel in sel_block.split(","):
            s = raw_sel.strip()
            if not s:
                continue
            if s in (":root", "html", "body"):
                scoped.append(".wcard")
            elif s == "*":
                scoped.append(".wcard,.wcard *")
            elif s.startswith("body."):
                scoped.append(".wcard." + s[5:])
            elif s.startswith("body "):
                scoped.append(".wcard " + s[5:])
            else:
                scoped.append(".wcard " + s)
        out.append(f"{','.join(scoped)}{{{body}}}")
    return "\n".join(out)


def _champ_win_edge(
    stats: pw.WrappedStats,
    champs: dict[str, Any],
    *,
    min_games: int = 8,
    prior: int = 5,
    min_pp: float = 0.10,
) -> dict[str, Any] | None:
    best = None
    for c in stats.champions:
        pop = (champs.get(c["champion_id"]) or {}).get("rawWr")
        if not pop or c["games"] < min_games:
            continue
        gap = (c["wins"] + prior * pop) / (c["games"] + prior) - pop
        if gap >= min_pp and (best is None or gap > best["gap"]):
            best = {"champion_id": c["champion_id"], "wr": c["win_rate"], "pop": pop, "gap": gap}
    return best


def _score_pill(rating: float) -> str:
    import numpy as np

    xs, ys = zip(*pw.RATING_CURVE)
    top = ""
    if rating >= 8:
        frac = 1 - float(np.interp(rating, ys, xs))
        top = f'<span class="tp">前 {max(1, math.ceil(round(frac * 100, 6)))}%</span>'
    return f'<div class="score">評分 <b class="num">{rating:.1f}</b><span class="of"> / 10</span>{top}</div>'


def _review_card(
    g: dict | None,
    meta: dict,
    names: dict,
    champ_ref: dict,
    *,
    item_url: Callable[[str], str | None],
    aug_url: Callable[[str], str],
    min_ref_games: int = 30,
) -> str:
    if not g:
        return ""
    res = '<span class="res win">勝利</span>' if g["win"] else '<span class="res loss">落敗</span>'
    when = datetime.fromtimestamp(g["created_ms"] / 1000).strftime("%Y/%m/%d")
    head = (
        '<div class="rtop"><div class="rlab">本命代表戰</div>'
        + (_score_pill(g["rating"]) if g.get("rating") is not None else "")
        + f'</div><div class="rmeta">{res}<span>{g["seconds"] // 60}:{g["seconds"] % 60:02d}</span><span>{when}</span></div>'
    )
    cells = [("KDA", f'{g["kills"]}/{g["deaths"]}/{g["assists"]}')]
    if g.get("tank") is not None:
        cells.append(("承受傷害", f'{g["tank"]:,}'))
    if g.get("heal"):
        cells.append(("補血", f'{g["heal"]:,}'))
    if g.get("multi", 0) >= 2:
        cells.append(("最大連殺", MULTI_WORDS[g["multi"]]))
    cells = cells[:4]
    stats_html = (
        f'<div class="rstats" style="grid-template-columns:repeat({len(cells)},auto)">'
        + "".join(f'<div><div class="v num">{v}</div><div class="k">{k}</div></div>' for k, v in cells)
        + "</div>"
    )
    items = [item_url(str(i)) for i in g.get("items") or [] if is_review_item(i)]
    raw_augs = [(str(a), real_augment(names, a)) for a in g.get("augments") or []]
    valid_augs = [(aid, m) for aid, m in raw_augs if m and m.get("icon")]
    c_wr = (names.get("champ_aug_wr") or {}).get(str(g.get("champion_id"))) or {}
    rar_rank = {"kPrismatic": 3, "kGold": 2, "kSilver": 1}
    # Put highest champion-WR augments at the end so they can be expanded with names.
    valid_augs.sort(key=lambda pair: (c_wr.get(pair[0], -1.0), rar_rank.get(pair[1].get("rarity") or "", 0)))
    # Greedily expand up to the last 2 augments within a single-row 840px width budget.
    named_idx: set[int] = set()
    used_w = len(valid_augs) * 96 - (12 if valid_augs else 0)
    for pos in range(len(valid_augs) - 1, max(-1, len(valid_augs) - 3), -1):
        nm = str(valid_augs[pos][1].get("name") or "").strip()
        if not nm:
            continue
        extra_w = 14 + (154 if len(nm) >= 6 else len(nm) * 26) + 20
        if not named_idx or used_w + extra_w <= 840:
            named_idx.add(pos)
            used_w += extra_w
    kit = "".join(f'<img src="{html.escape(u, quote=True)}" crossorigin="anonymous">' for u in items if u)
    kit_a_parts: list[str] = []
    for pos, (_, m) in enumerate(valid_augs):
        icon_tag = f'<img class="a" src="{html.escape(aug_url(m["icon"]), quote=True)}" crossorigin="anonymous">'
        if pos in named_idx:
            nm = str(m.get("name") or "").strip()
            is_long = len(nm) >= 6
            cls = "aug-feat is-long" if is_long else "aug-feat"
            feat_icon = (
                f'<img class="a" src="{html.escape(aug_url(m["icon"]), quote=True)}" crossorigin="anonymous"'
                ' style="width:84px;height:84px;border:0;border-radius:0;flex:none;background:#0b0e13">'
            )
            name_style = (
                "font-size:21px;font-weight:900;color:#fff;line-height:1.18;white-space:normal;max-width:154px;"
                "display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;text-overflow:ellipsis"
                if is_long
                else "font-size:26px;font-weight:900;color:#fff;line-height:1.18;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"
            )
            kit_a_parts.append(
                f'<span class="{cls}" style="display:inline-flex;align-items:center;gap:14px;height:84px;padding:0 20px 0 0;'
                'border-radius:14px;border:1px solid rgba(216,180,254,.5);background:rgba(11,14,19,.86);overflow:hidden;flex:0 1 auto;min-width:0">'
                f'{feat_icon}<span class="af-name" style="{name_style}">{html.escape(nm)}</span></span>'
            )
        else:
            kit_a_parts.append(icon_tag)
    kit_a = "".join(kit_a_parts)
    cmp_html = ""
    ref, pm = champ_ref.get(g["champion_id"]), g.get("per_minute")
    role = (meta.get("tags") or [""])[0]
    if g.get("multi", 0) >= 4:
        cmp_html = f'<div class="rcmp">這場拿下<b>{MULTI_WORDS[g["multi"]]}</b></div>'
    elif ref and pm and ref[0] >= min_ref_games:
        ratios = {
            key: pm[i] / ref[1 + i]
            for i, key in enumerate(pw.EDGE_KEYS)
            if key in REVIEW_METRICS and ref[1 + i] > 0 and role in REVIEW_ROLE_ONLY.get(key, {role})
        }
        best = next(((ratios[k], k) for k in REVIEW_METRICS if ratios.get(k, 0) >= 1.3), None) or max(
            ((v, k) for k, v in ratios.items()), default=None
        )
        if best and best[0] >= 1.1:
            word, who = pw.EDGE_WORDS[best[1]], html.escape(meta["name"])
            cmp_html = (
                f'<div class="rcmp">這場的{word}是一般{who}玩家的 <b>{best[0]:.1f} 倍</b></div>'
                if best[0] >= 1.5
                else f'<div class="rcmp">這場的{word}比一般{who}玩家高 <b>{(best[0] - 1) * 100:.0f}%</b></div>'
            )
    return (
        f'<div class="review">{head}'
        f'<div class="rbig"><div class="v num">{g["damage"]:,}</div><div class="k">對英雄傷害</div></div>'
        f"{stats_html}<div class=\"rkit\">{kit}</div>"
        + (f'<div class="rkit">{kit_a}</div>' if kit_a else "")
        + f"{cmp_html}</div>"
    )


def build_wrapped_payload(
    stats: pw.WrappedStats,
    names: dict[str, Any],
    percentile: float | None,
    *,
    style: str = DEFAULT_STYLE,
    champ_ref: dict[str, Any] | None = None,
    pool_ref: dict[str, Any] | None = None,
    everyone_blue: float | None = None,
    badge_ref: dict[str, Any] | None = None,
    class_wr: dict[str, float] | None = None,
    masks: dict[str, str] | None = None,
    emblem: str = "original",
    tile_url: Callable[[str], str],
    splash_url: Callable[[str], str],
    item_url: Callable[[str], str | None],
    aug_url: Callable[[str], str],
    emblem_url: str,
) -> dict[str, Any]:
    """Build JSON-serializable card markup & metadata for the web story player."""
    if style not in STYLES:
        style = DEFAULT_STYLE
    champs = names["champs"]
    top = [c for c in stats.champions if c["champion_id"] in champs][:5]
    if not stats.games or not top:
        raise WrappedNotEnoughGames(stats.riot_id)

    masks = masks or {}
    c1 = top[0]
    c1_meta = champs[c1["champion_id"]]
    tiles = {c["champion_id"]: tile_url(champs[c["champion_id"]]["alias"]) for c in top}
    augs = [(a, real_augment(names, a["augment_id"])) for a in stats.augments]
    augs = [(a, m, aug_url(m["icon"])) for a, m in augs if m and m.get("icon")][:5]
    a1 = augs[0] if augs else None

    name, _, tag = stats.riot_id.partition("#")
    # 職業卡標題與頭像徽章共用同一個 verdict，避免同一人被說成兩種職業
    class_rows, _ = pw.class_breakdown(stats.champions, champs, class_wr=class_wr)
    verdict = pw.pick_role_verdict(class_rows, pw.everyone_role_share(champs), class_wr)
    rbadge = pw.role_badge(verdict, class_rows)
    badge = (
        pw.pick_badge(pw.player_badge_stats(stats, badge_ref, pool_ref=pool_ref), badge_ref)
        or pw.pick_fallback_badge(stats, champs)
    )
    pool = len(champs)
    played = len({c["champion_id"] for c in stats.champions if c["champion_id"] in champs})
    missing = [champs[k]["name"] for k in champs if k not in {c["champion_id"] for c in stats.champions}]
    if badge:
        class_fact = re.sub(r"(\d+%)", r"<b>\1</b>", html.escape(badge["text"]))
    elif cw := _champ_win_edge(stats, champs):
        class_fact = (
            f'你的{html.escape(champs[cw["champion_id"]]["name"])}勝率 <b>{cw["wr"] * 100:.0f}%</b>，'
            f'其他人只有 <b>{cw["pop"] * 100:.0f}%</b>'
        )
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
        return html.escape(meta["name"]), tile_url(meta["alias"])

    bk = stats.best_rated or {}

    def combo_html(c: dict | None, good: bool) -> str:
        aug_m = real_augment(names, c["augment_id"]) if c else None
        ch = champs.get(c["champion_id"]) if c else None
        if not (c and aug_m and ch and aug_m.get("icon")):
            return ""
        n, w = c["games"], c["wins"]
        line = (
            f"{n} 場全勝"
            if w == n
            else f"{n} 場全敗"
            if w == 0
            else f'{n} 場贏 {w} 場・勝率 {c["win_rate"] * 100:.0f}%'
        )
        label = ("不敗組合" if w == n else "最強組合") if good else "別再選了"
        return (
            f'<div class="combo {"good" if good else "bad"}"><div class="pair">'
            f'<img src="{html.escape(tile_url(ch["alias"]), quote=True)}" crossorigin="anonymous"><span>+</span>'
            f'<img src="{html.escape(aug_url(aug_m["icon"]), quote=True)}" crossorigin="anonymous"></div>'
            f'<div><div class="lab">{label}</div><div class="t"><b>{html.escape(ch["name"])}</b> 搭配 '
            f'<b>{html.escape(aug_m["name"])}</b></div><div class="s">{line}</div></div></div>'
        )

    def pair_html() -> str:
        for c in stats.aug_pairs:
            ms = [real_augment(names, a) for a in c["augments"]]
            if not all(m and m.get("icon") for m in ms) or c["win_rate"] <= stats.wins / max(stats.games, 1):
                continue
            n, w = c["games"], c["wins"]
            line = f"{n} 場全勝" if w == n else f'{n} 場贏 {w} 場・勝率 {c["win_rate"] * 100:.0f}%'
            imgs = '<span>+</span>'.join(
                f'<img src="{html.escape(aug_url(m["icon"]), quote=True)}" crossorigin="anonymous">' for m in ms
            )
            return (
                f'<div class="combo good"><div class="pair">{imgs}</div>'
                f'<div><div class="lab">最強海克斯組合</div><div class="t"><b>{html.escape(ms[0]["name"])}</b> 搭配 '
                f'<b>{html.escape(ms[1]["name"])}</b></div><div class="s">{line}</div></div></div>'
            )
        return ""

    combos_html = combo_html(stats.best_combo, True) + pair_html() + combo_html(stats.worst_combo, False)

    def high(label: str, game: dict | None, val: str, sub: str = "") -> tuple[str, str]:
        nm, turl = mini(game)
        img_tag = f'<img src="{html.escape(turl, quote=True)}" crossorigin="anonymous">' if turl else ""
        return label, (
            f'<div class="best">{img_tag}<div><div class="v num">{val}</div>'
            f'<div class="c">{nm}{sub}</div></div></div>'
        )

    def class_high() -> tuple[str, str]:
        role_name = (rbadge or {}).get("role")
        if role_name == "Tank" and stats.best_tank:
            return high("最高承受傷害", stats.best_tank, f"{stats.best_tank['value']:,}")
        return high("最高輸出", stats.best_damage, f"{(stats.best_damage or {}).get('damage', 0):,}")

    tiles_ = [
        class_high(),
        high(
            "年度最高分",
            stats.best_rated,
            f"{bk.get('rating', 0):.1f}<small> / 10</small>",
            f" · {bk.get('kills', 0)}/{bk.get('deaths', 0)}/{bk.get('assists', 0)}",
        ),
    ]
    stat_panels = "".join(f'<div class="panel"><div class="k">{k}</div>{v}</div>' for k, v in tiles_)

    def fi(src: str, name_: str, sub: str) -> str:
        return (
            f'<div class="fi"><img src="{html.escape(src, quote=True)}" crossorigin="anonymous">'
            f'<div><div class="n">{html.escape(name_)}</div><div class="c">{sub}</div></div></div>'
        )

    blocks = [
        (
            "最常玩的英雄",
            '<div class="fr">'
            + "".join(
                fi(
                    tiles[c["champion_id"]],
                    champs[c["champion_id"]]["name"],
                    f'{c["games"]} 場</div><div class="c">勝率 {_pct(c["win_rate"])}%',
                )
                for c in top[:3]
            )
            + "</div>",
        )
    ]

    def duo_tag(i: int, d: dict) -> str:
        gap = d["win_rate"] - stats.win_rate
        if d["games"] < 10:
            tag_label, up = "新朋友", False
        elif gap >= 0.03:
            tag_label, up = "上分搭檔", True
        elif gap <= -0.03:
            tag_label, up = "快樂送分組", False
        elif i == 1:
            tag_label, up = "形影不離", True
        else:
            tag_label, up = "老戰友", False
        return f'<div class="rel{" up" if up else ""}">{tag_label}</div>'

    def duo_face(d: dict) -> str:
        meta = champs.get(str(d.get("champion_id")))
        return (
            f'<img class="df" src="{html.escape(tile_url(meta["alias"]), quote=True)}" crossorigin="anonymous">'
            if meta
            else '<i class="df"></i>'
        )

    duo_rows = "".join(
        f'<div class="drow"><div class="dr num">{i}</div>{duo_face(d)}'
        f'<div class="dn">{html.escape(d["riot_id"].partition("#")[0])}'
        f'<small>#{html.escape(d["riot_id"].partition("#")[2])}</small></div>{duo_tag(i, d)}'
        f'<div class="dg num">{d["games"]}<small> 場</small></div>'
        f'<div class="dw num"><small>勝率 </small>{_pct(d["win_rate"])}<small>%</small></div></div>'
        for i, d in enumerate(stats.duos[:3], 1)
    )
    if duo_rows:
        blocks.append(("最常一起玩的隊友", duo_rows))
    p1_plain = "".join(f'<div class="p1"><div class="k">{k}</div>{v}</div>' for k, v in blocks)
    more = f'<div class="more">比 <b>{_rank_pct(percentile)}%</b> 的人還多</div>' if percentile is not None else ""

    tv = stats.trivia or {}
    hours = stats.seconds_played / 3600
    hours_note = f"等於 <b>{hours / 24:.0f}</b> 天不吃不睡" if hours >= 48 else f"夠看完 <b>{hours / 2:.0f}</b> 部電影"
    sides_html = ""
    sd = tv.get("side") or {}
    if sd:
        (bg, bw), (rg, rw) = sd["blue"], sd["red"]
        bwr, rwr = (bw / bg if bg else 0), (rw / rg if rg else 0)
        verdict_side = pw.side_verdict((bg, bw), (rg, rw), everyone_blue)
        note = {
            "兩邊都強": "紅藍兩邊都強",
            "blue": "你一到藍方就醒了",
            "red": "你紅方表現特別神",
            "same": "藍方勝率本來就比較高",
        }.get(verdict_side, "")
        sides_html = (
            f'<div class="panel sides"><div class="k">紅藍方勝率</div>'
            f'<div class="row"><span class="v blue">藍方</span><span class="v num blue">{_pct(bwr)}<small>% · {bg} 場</small></span></div>'
            f'<div class="row"><span class="v red">紅方</span><span class="v num red">{_pct(rwr)}<small>% · {rg} 場</small></span></div>'
            f'<div class="note">{note}</div></div>'
        )
    facts: list[tuple[str, str, str]] = []
    if tv.get("pentas"):
        facts.append(("五殺PENTA", f'{tv["pentas"]}<small> 次</small>', "整隊被你一個人收掉"))
    elif tv.get("quadras"):
        facts.append(("四殺", f'{tv["quadras"]}<small> 次</small>', "差一隻就五殺"))
    if lg := tv.get("longest"):
        nm, _ = mini(lg)
        facts.append(
            (
                "最長的一場",
                f'{lg["seconds"] // 60}<small> 分 </small>{lg["seconds"] % 60:02d}<small> 秒</small>',
                f'{nm} · {"贏了" if lg["win"] else "輸了"}',
            )
        )
    if bw_ := stats.busiest_weekday:
        facts.append(("最常玩的日子", WEEKDAYS[bw_["weekday"]], f'{bw_["games"]:,} 場'))
    if bh := stats.busiest_hour:
        facts.append(("最常玩的時間", _hour_label(bh["hour"]), f'{bh["games"]:,} 場'))
    if tv.get("first_bloods"):
        facts.append(("拿下第一滴血", f'{tv["first_bloods"]:,}<small> 次</small>', "開場就見血"))
    if tv.get("kills"):
        facts.append(("總擊殺", f'{tv["kills"]:,}', f'陣亡 {tv.get("deaths", 0):,} 次'))
    trivia_html = "".join(
        f'<div class="panel"><div class="k">{k}</div><div class="v num">{v}</div><div class="s">{t}</div></div>'
        for k, v, t in facts[:6]
    )

    if verdict:
        v_kind, v_role, v_row, v_ratio = verdict["kind"], verdict["role"], verdict["row"], verdict["ratio"]
        rname = _role_zh(v_role)
        if v_kind == "top":
            classes_title = f"你是頂尖{rname}玩家"
            if v_ratio >= 1.2:
                classes_fact = f'{rname}佔你 <b>{_pct(v_row["share"])}%</b> 的場次，是一般人的 <b>{v_ratio:.1f} 倍</b>'
            else:
                classes_fact = f'{rname}佔你 <b>{_pct(v_row["share"])}%</b> 的場次'
        elif v_kind == "hidden":
            classes_title = f"你是隱藏的{rname}玩家"
            classes_fact = f'{rname}只佔你 <b>{_pct(v_row["share"])}%</b> 的場次，勝率卻有 <b>{_pct(v_row["win_rate"])}%</b>'
        elif v_kind == "play_more":
            classes_title = f"你應該多玩{rname}"
            classes_fact = f'{rname}佔你 <b>{_pct(v_row["share"])}%</b> 的場次，勝率高達 <b>{_pct(v_row["win_rate"])}%</b>'
        elif v_kind == "loyal":
            classes_title = f"你是死忠{rname}玩家"
            classes_fact = f'{rname}佔你 <b>{_pct(v_row["share"])}%</b> 的場次，是一般人的 <b>{v_ratio:.1f} 倍</b>'
        elif v_kind == "allrounder":
            classes_title = "你是全能玩家"
            classes_fact = "你會根據陣容，選出最適合的英雄！"
        else:
            classes_title = f"你最常玩{rname}"
            classes_fact = f'佔你 <b>{_pct(v_row["share"])}%</b> 的場次'
    else:
        classes_title = classes_fact = ""
    top_share = max((r["share"] for r in class_rows), default=1) or 1
    open_role = verdict["role"] if verdict else None

    def class_row(r: dict) -> str:
        is_open = r["role"] == open_role
        row = (
            f'<div class="crow">'
            f'<div class="cn"><i class="ci" style="--m:url(\'{masks.get(r["role"], "")}\')"></i>{_role_zh(r["role"])}</div>'
            f'<div class="cg"><div class="v num">{r["games"]}<small> 場</small></div>'
            f'<div class="bar"><i style="width:{r["share"] / top_share * 100:.1f}%"></i></div></div>'
            f'<div class="cw num">{_pct(r["win_rate"])}<small>%</small></div>'
            f'<div class="cc">'
            + (
                ""
                if is_open
                else "".join(
                    f'<img src="{html.escape(tile_url(champs[c["champion_id"]]["alias"]), quote=True)}" crossorigin="anonymous">'
                    for c in r["champions"]
                    if c["champion_id"] in champs
                )
            )
            + "</div></div>"
        )
        if not is_open:
            return row
        known = [c for c in r["all_champions"] if c["champion_id"] in champs]
        full = [c for c in known if c["games"] >= 3][:4]
        detail = "".join(
            fi(
                tile_url(champs[c["champion_id"]]["alias"]),
                champs[c["champion_id"]]["name"],
                f'{c["games"]} 場 · 勝率 {_pct(c["win_rate"])}%',
            )
            for c in full
        )
        rest = [c for c in known if c not in full][:9]
        if rest and len(full) < 4:
            detail += '<div class="cicons">' + "".join(
                f'<img src="{html.escape(tile_url(champs[c["champion_id"]]["alias"]), quote=True)}" crossorigin="anonymous">'
                for c in rest
            ) + "</div>"
        return f'<div class="copen">{row}<div class="cdet">{detail}</div></div>'

    classes_html = "".join(class_row(r) for r in class_rows)
    persona_html = f'<div class="persona">{html.escape(badge["title"])}</div>' if badge else ""
    # 職業徽章掛在頭像下緣（樣式在 player_wrapped.html .rbadge）
    role_badge = ""
    if rbadge:
        icon = (
            "" if rbadge["kind"] == "allrounder"
            else f'<i style="--m:url({masks.get(rbadge["role"], "")})"></i>'
        )
        role_badge = (
            f'<span class="rbadge"><span><span><span>{icon}'
            f'<b>{badge_label(rbadge)}</b></span></span></span></span>'
        )
    edge_line = f'<div class="edge">{class_fact}</div>' if class_fact else ""
    review_html = _review_card(
        stats.fav_best_game,
        c1_meta,
        names,
        champ_ref or {},
        item_url=item_url,
        aug_url=aug_url,
    )
    aug_rest = "".join(
        f'<div class="cell panel"><img src="{html.escape(icon, quote=True)}" crossorigin="anonymous">'
        f'<div><div class="rank">#{i}</div><div class="n">{html.escape(m["name"])}</div>'
        f'<div class="s">{a["games"]} 次 · 勝率 {_pct(a["win_rate"])}%</div></div></div>'
        for i, (a, m, icon) in enumerate(augs[1:], 2)
    )

    profile_html = (
        '<div class="pc only-a"><div class="main">'
        f'<div class="head"><div class="avawrap"><div class="ava"><img src="{html.escape(tiles[c1["champion_id"]], quote=True)}" crossorigin="anonymous"></div>{role_badge}</div>'
        f'<div><div class="pname" style="--nsize:{_name_size(name)}px">{html.escape(name)}</div>'
        f'<div class="tag">#{html.escape(tag)}</div>{persona_html}{edge_line}</div></div>'
        '<div class="rule"></div>'
        f'<div class="totals"><div><div class="k">總場次</div><div class="v num">{stats.games:,}<small> 場</small></div></div>'
        f'<div class="wr"><div class="k">勝率</div><div class="v num">{_pct(stats.win_rate)}<small>%</small></div></div></div>'
        f'{more}<div class="p1s">{p1_plain}</div></div></div>'
    )
    hero_html = (
        '<div class="kick">我的本命英雄</div>'
        f'<div class="ttl">{html.escape(c1_meta["name"])}</div>'
        f'<div class="fact">玩了 <b>{c1["games"]}</b> 場 · 勝率 <b>{_pct(c1["win_rate"])}%</b></div>'
        f'{review_html}<div class="hgrid">{stat_panels}</div>'
    )
    classes_card_html = (
        f'<div class="ttl">{classes_title}</div>'
        f'<div class="fact">{classes_fact}</div>'
        f'<div class="panel ctab"><div class="chead"><span>職業</span><span>場次</span><span>勝率</span><span>最常玩</span></div>{classes_html}</div>'
    )
    aug_html = (
        '<div class="kick">我最常選的海克斯</div>'
        f'<div class="panel atop"><div class="icon"><img src="{html.escape(a1[2], quote=True)}" crossorigin="anonymous"></div>'
        f'<div><div class="r1">#1</div><div class="nm">{html.escape(a1[1]["name"])}</div>'
        f'<div class="st">選了 <b>{a1[0]["games"]}</b> 次 · 勝率 <b>{_pct(a1[0]["win_rate"])}%</b></div></div></div>'
        f'<div class="agrid">{aug_rest}</div><div class="combos">{combos_html}</div>'
    ) if a1 else ""
    trivia_card_html = (
        '<div class="kick">冷知識</div>'
        f'<div class="panel big"><div class="k">你在大亂鬥花了</div><div class="v num">{stats.seconds_played / 3600:,.0f}<small> 小時</small></div>'
        f'<div class="s">{hours_note}</div></div>{sides_html}<div class="tgrid">{trivia_html}</div>'
    )

    cards: list[dict[str, str]] = [
        {"id": "profile", "html": profile_html},
        {"id": "hero", "html": hero_html},
    ]
    if class_rows:
        cards.append({"id": "classes", "html": classes_card_html})
    if a1:
        cards.append({"id": "aug", "html": aug_html})
    cards.append({"id": "trivia", "html": trivia_card_html})

    colour_role = rbadge["role"] if rbadge else None
    if style == "hextech":
        pal = HEXTECH
    elif style in BERRY:
        pal = BERRY[style]
    elif style == "class":
        pal = CLASS_COLOURS.get(colour_role, HEXTECH)
    else:
        pal = BERRY[DEFAULT_STYLE]

    return {
        "riot_id": stats.riot_id,
        "name": name,
        "tag": tag,
        "style": style,
        "variant": STYLES[style] + (" mono" if emblem == "mono" else ""),
        "palette": pal,
        "art_url": splash_url(c1_meta["alias"]),
        "emblem_url": emblem_url,
        "hero": c1_meta["name"],
        "persona": badge["title"] if badge else "",
        "class_title": classes_title,
        "role_badge": badge_label(rbadge) if rbadge else "",
        "games": stats.games,
        "wr": int(round(stats.win_rate * 100)),
        "cards": cards,
    }
