"""Year-in-review ("wrapped") stats for one player, read straight from games.db.

Why this reads the live collector DB
------------------------------------
The audited player-history snapshot (``aram_nn.site.player_history_*``) is built
for a public, privacy-hardened lookup service and was last rebuilt 2026-08-14.
A wrapped card needs the season up to yesterday, and it is produced locally by
the operator, so this module opens ``games.db`` read-only (``mode=ro`` +
``query_only``) and never writes, indexes or checkpoints it.

Coverage limits that the card must state honestly
-------------------------------------------------
* Player -> game linkage only exists from ~2026-06 (older rows have no
  ``participants_private_json``), so the window starts there.
* Only games the crawler captured are counted: "收錄場次", not total played.

Cost
----
One player is ~1 ms for the timeline plus ~2 ms per game.  The "more games than
X% of players" percentile needs a GROUP BY over every player (~7.5 min), so it
is computed once and cached as a small histogram (see ``games_histogram``).
"""

from __future__ import annotations

import bisect
import glob
import json
import math
import os
import re
import sqlite3
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# 2026-06-01 00:00 +08:00 - first month with player-linked games.
DEFAULT_SINCE_MS = 1780243200000
QUEUE_MAYHEM = 2400


class PlayerNotFound(LookupError):
    pass


@dataclass
class Resolved:
    puuid: str
    riot_id: str
    source: str  # "players-parquet" | "recent-scan"


@dataclass
class WrappedStats:
    riot_id: str
    first_ms: int
    last_ms: int
    games: int
    wins: int
    seconds_played: int
    champions: list[dict] = field(default_factory=list)   # games desc
    augments: list[dict] = field(default_factory=list)    # picks desc
    roles: list[dict] = field(default_factory=list)       # games desc
    best_duo: dict | None = None
    longest_win_streak: int = 0
    best_game: dict | None = None
    busiest_month: dict | None = None
    avg_kda: dict | None = None
    games_percentile: float | None = None  # share of players with fewer games
    busiest_weekday: dict | None = None  # {weekday: 0=Mon..6=Sun, games}
    busiest_hour: dict | None = None     # {hour: 0..23 local, games}
    profile_icon: int | None = None      # latest LCU profileIcon id
    best_damage: dict | None = None      # single game with most champion damage
    best_rated: dict | None = None       # single game with the highest 1–10 game rating
    items: list[dict] = field(default_factory=list)       # {item_id, games} desc, once per game
    best_combo: dict | None = None       # champion+augment pair with the best shrunk win rate
    role_metrics: dict = field(default_factory=dict)      # tag -> {games, dmg, heal, tank, cs} per-minute means
    best_tank: dict | None = None        # single game with most damage absorbed (taken + mitigated)
    best_heal: dict | None = None        # single game with most healing
    worst_combo: dict | None = None      # champion+augment pair with the worst shrunk win rate
    aug_pairs: list = field(default_factory=list)  # augment+augment pairs, best shrunk win rate first
    edge_means: dict = field(default_factory=dict)        # EDGE_KEYS -> {mine, expected} per-minute means
    fav_best_game: dict | None = None    # highest-rated game on the most-played champion
    duos: list = field(default_factory=list)  # teammates with >= min_duo_games together, most games first
    trivia: dict = field(default_factory=dict)
    length_rel: float | None = None      # mean of game length / that patch's mean game length

    @property
    def win_rate(self) -> float:
        return self.wins / self.games if self.games else 0.0

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["win_rate"] = self.win_rate
        return d


def connect_readonly(db_path: str | Path) -> sqlite3.Connection:
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=30)
    con.execute("PRAGMA query_only = ON")
    return con


_INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad]")


def _clean_riot_id(s: str) -> str:
    return unicodedata.normalize("NFKC", _INVISIBLE_RE.sub("", s)).strip()


def _norm_part(s: str) -> str:
    return "".join(_clean_riot_id(s).split()).casefold()


def _norm_riot_id(riot_id: str) -> str:
    cleaned = _clean_riot_id(riot_id)
    if "#" not in cleaned:
        return "".join(cleaned.split()).casefold()
    n, t = cleaned.rsplit("#", 1)
    return f"{_norm_part(n)}#{_norm_part(t)}"


def _split_riot_id(riot_id: str) -> tuple[str, str]:
    cleaned = _clean_riot_id(riot_id)
    if "#" not in cleaned:
        raise ValueError('Riot ID must look like "名字#TAG"')
    name, tag = cleaned.rsplit("#", 1)
    name, tag = name.strip(), tag.strip()
    if not name or not tag:
        raise ValueError('Riot ID must look like "名字#TAG"')
    return name, tag


def resolve_riot_id(
    con: sqlite3.Connection,
    riot_id: str,
    *,
    players_glob: str | None = None,
    scan_rows: int = 300_000,
) -> Resolved:
    """Riot ID -> LCU puuid.

    1. newest ``data/ratings/players__q2400__*.parquet`` (instant, may be stale);
    2. otherwise scan the newest ``scan_rows`` games for ``"riotId":"name#tag"``.
    Riot IDs are case- and whitespace-insensitive (and NFKC-normalized), so both
    steps ignore case, spaces, full-width characters, and invisible BiDi marks.
    """
    name, tag = _split_riot_id(riot_id)
    want_name = _norm_part(name)
    want_tag = _norm_part(tag)
    want_norm = f"{want_name}#{want_tag}"

    files = sorted(glob.glob(players_glob)) if players_glob else []
    if files:
        import pyarrow.compute as pc
        import pyarrow.parquet as pq

        t = pq.read_table(files[-1], columns=["puuid", "game_name", "tag_line"])
        hit = t.filter(pc.and_(
            pc.equal(pc.utf8_lower(pc.replace_substring_regex(t["game_name"], r"\s+", "")), want_name),
            pc.equal(pc.utf8_lower(pc.replace_substring_regex(t["tag_line"], r"\s+", "")), want_tag),
        )).to_pylist()
        if hit:
            r = hit[0]
            return Resolved(r["puuid"], f"{r['game_name']}#{r['tag_line']}", "players-parquet")

    # Quoted value only, so JSON separator spacing does not matter; the parse
    # below confirms it really is the riotId field.
    esc_like = lambda s: s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # noqa: E731
    max_rowid = con.execute("SELECT max(rowid) FROM games").fetchone()[0] or 0
    patterns = [f'%"{esc_like(f"{name}#{tag}")}"%']
    if want_name and want_tag:
        fuzzy_name = "%".join(esc_like(ch) for ch in want_name)
        fuzzy_tag = "%".join(esc_like(ch) for ch in want_tag)
        fuzzy_pat = f'%"{fuzzy_name}#{fuzzy_tag}"%'
        if fuzzy_pat not in patterns:
            patterns.append(fuzzy_pat)
    for pat in patterns:
        rows = con.execute(
            "SELECT participants_private_json FROM games WHERE rowid > ? "
            "AND participants_private_json LIKE ? ESCAPE '\\' ORDER BY rowid DESC LIMIT 50",
            (max_rowid - scan_rows, pat),
        ).fetchall()
        for (raw_json,) in rows:
            for p in json.loads(raw_json):
                rid = str(p.get("riotId") or "")
                if _norm_riot_id(rid) == want_norm and p.get("puuid"):
                    return Resolved(p["puuid"], rid, "recent-scan")
    raise PlayerNotFound(riot_id)


def games_histogram(con: sqlite3.Connection, cache_path: Path, since_ms: int, max_age_h: float = 24.0) -> dict[int, int]:
    """{games_played: n_players} across every indexed player since ``since_ms``.

    Cached as JSON because the GROUP BY scans the whole 66M-row index.
    """
    try:
        if time.time() - cache_path.stat().st_mtime < max_age_h * 3600:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if data.get("since_ms") == since_ms:
                return {int(k): v for k, v in data["hist"].items()}
    except (OSError, ValueError, KeyError):
        pass
    hist: Counter[int] = Counter()
    for (n,) in con.execute(
        "SELECT count(*) FROM game_participants WHERE created_ms >= ? AND queue_id = ? GROUP BY puuid",
        (since_ms, QUEUE_MAYHEM),
    ):
        hist[int(n)] += 1
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"since_ms": since_ms, "built_at": int(time.time()),
                               "hist": {str(k): v for k, v in sorted(hist.items())}}), encoding="utf-8")
    os.replace(tmp, cache_path)
    return dict(hist)


def patch_length_means(con: sqlite3.Connection, cache_path: Path, *, every: int = 100_000, sample: int = 3_000,
                       max_age_h: float = 24.0 * 7) -> dict[str, float]:
    """{patch: mean Mayhem game length in minutes}, from evenly spaced rowid samples.

    Game length drifts by patch (17.5 min in Oct 2025, 19.5 min in late Nov 2026),
    so the 速戰速決 / 不要 G badges compare each game with its own patch.
    """
    try:
        if time.time() - cache_path.stat().st_mtime < max_age_h * 3600:
            return json.loads(cache_path.read_text(encoding="utf-8"))["means"]
    except (OSError, ValueError, KeyError):
        pass
    hi = con.execute("SELECT max(rowid) FROM games").fetchone()[0] or 0
    acc: dict[str, list] = defaultdict(lambda: [0.0, 0])
    for lo in range(0, hi, every):
        for patch, dur in con.execute(
            "SELECT patch, duration_sec FROM games WHERE rowid > ? AND rowid <= ? AND queue_id = ? AND duration_sec > 300",
            (lo, lo + sample, QUEUE_MAYHEM),
        ):
            acc[str(patch)][0] += dur / 60.0
            acc[str(patch)][1] += 1
    means = {k: round(v[0] / v[1], 3) for k, v in acc.items() if v[1] >= 200}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"built_at": int(time.time()), "means": means}), encoding="utf-8")
    os.replace(tmp, cache_path)
    return means


def _rel_length(patch, duration_sec, patch_len: dict | None) -> float | None:
    base = (patch_len or {}).get(str(patch))
    return (float(duration_sec) / 60.0) / base if base and duration_sec else None


def blue_win_rate(con: sqlite3.Connection, cache_path: Path, *, window: int = 200_000,
                  max_age_h: float = 24.0) -> float | None:
    """Everyone's blue-side win rate over the newest ``window`` games rows.

    A rowid window, not a created_ms filter: ``queue_id = ? ORDER BY rowid``
    style scans of the full table take minutes.
    """
    try:
        if time.time() - cache_path.stat().st_mtime < max_age_h * 3600:
            return float(json.loads(cache_path.read_text(encoding="utf-8"))["blue_win_rate"])
    except (OSError, ValueError, KeyError):
        pass
    top = con.execute("SELECT max(rowid) FROM games").fetchone()[0] or 0
    n, rate = con.execute("SELECT count(*), avg(blue_wins) FROM games WHERE rowid > ? AND queue_id = ?",
                          (top - window, QUEUE_MAYHEM)).fetchone()
    if not n or rate is None:
        return None
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"blue_win_rate": rate, "games": n, "built_at": int(time.time())}), encoding="utf-8")
    os.replace(tmp, cache_path)
    return float(rate)


def side_verdict(blue: tuple[int, int], red: tuple[int, int], everyone_blue: float | None) -> str:
    """Compare this player's blue-minus-red win-rate gap with everyone's gap."""
    (bg, bw), (rg, rw) = blue, red
    if not (bg and rg):
        return ""
    bwr, rwr = bw / bg, rw / rg
    gap = bwr - rwr
    base = 2 * everyone_blue - 1 if everyone_blue is not None else 0.0
    d = gap - base
    if bwr > 0.5 and rwr > 0.5 and abs(d) < 0.08:
        return "兩邊都強"
    if d >= 0.05:
        return "blue"
    if d <= -0.05:
        return "red"
    return "same"


def class_breakdown(champions: list[dict], champ_meta: dict, *, min_games: int = 10, prior: int = 10,
                    min_lift: float = 0.04, class_wr: dict | None = None) -> tuple[list[dict], dict | None]:
    """Per class (champion's first tag): games, wins, top-3 champions; plus the
    class to play more.

    The pick is the class (>= ``min_games``) whose win rate, shrunk toward the
    player's own overall rate by ``prior`` games, beats that overall rate the
    most, by at least ``min_lift``.  With ``class_wr`` (population win rate
    per class) the class's own edge is taken off first: Mages winning 54% for
    everyone does not make every player a "hidden Mage".
    """
    rows: dict[str, dict] = {}
    games = wins = 0
    for c in champions:
        tags = (champ_meta.get(c["champion_id"]) or {}).get("tags") or []
        if not tags:
            continue
        r = rows.setdefault(tags[0], {"role": tags[0], "games": 0, "wins": 0, "champions": []})
        r["games"] += c["games"]
        r["wins"] += c["wins"]
        r["champions"].append(c)
        games += c["games"]
        wins += c["wins"]
    out = sorted(rows.values(), key=lambda r: (-r["games"], -r["wins"]))
    for r in out:
        r["win_rate"] = r["wins"] / r["games"]
        r["share"] = r["games"] / games
        r["all_champions"] = sorted(r["champions"], key=lambda c: (-c["games"], -c["wins"]))
        r["champions"] = r["all_champions"][:3]
    p0 = wins / games if games else 0.5
    best = None
    for r in out:
        if r["games"] < min_games:
            continue
        lift = (r["wins"] + prior * p0) / (r["games"] + prior) - p0
        if class_wr and r["role"] in class_wr:
            lift -= class_wr[r["role"]] - 0.5
        if lift >= min_lift and (best is None or lift > best["lift"]):
            best = {**r, "lift": lift, "overall": p0}
    return out, best


def pick_role_verdict(
    class_rows: list[dict],
    everyone_share: dict[str, float],
    class_wr: dict[str, float] | None = None,
    *,
    beta: float = 0.4,
    prior: int = 15,
    e_pop_weight: float = 0.3,
    score_thresh: float = 0.16,
    override_score: float = 0.55,
    loyal_share: float = 0.45,
    loyal_override_share: float = 0.55,
    tvd_thresh: float = 0.20,
    allround_score: float = 0.30,
) -> dict | None:
    """Choose the headline role and title kind from win rate, volume, and pick share.

    Combines de-self-diluted win-rate edge (0.7 vs other roles + 0.3 vs
    population), empirical-Bayes shrinkage (``prior``), binomial confidence
    (sqrt(n)), and population-normalized pick preference ((share / pop) ** beta),
    while letting a high-pick main role with >= population win rate stay "top"
    unless another role overwhelmingly outperforms it. Balanced players
    (``tvd <= tvd_thresh``) without a strong standout (``score < allround_score``)
    resolve to "allrounder".
    """
    if not class_rows:
        return None
    tg = sum(r["games"] for r in class_rows)
    tw = sum(r["wins"] for r in class_rows)
    if tg <= 0:
        return None
    p0 = tw / tg
    min_games = max(10, min(25, round(0.05 * tg)))
    main = class_rows[0]
    main_role = main["role"]
    main_pop = everyone_share.get(main_role, 0.0)
    main_ratio = main["share"] / main_pop if main_pop > 0 else 1.0
    main_pop_wr = (class_wr or {}).get(main_role, 0.5)

    by_role = {r["role"]: r["share"] for r in class_rows}
    tvd = (0.5 * sum(abs(by_role.get(role, 0.0) - pop_s) for role, pop_s in everyone_share.items())
           if everyone_share else 1.0)

    best: dict | None = None
    for r in class_rows:
        role = r["role"]
        n_r = r["games"]
        w_r = r["wins"]
        wr_r = r["win_rate"]
        pop_share = everyone_share.get(role, 0.0)
        pop_wr = (class_wr or {}).get(role, 0.5)
        pick_ratio = r["share"] / pop_share if pop_share > 0 else 1.0
        p_other = (tw - w_r) / (tg - n_r) if tg > n_r else p0
        e_self = wr_r - (p_other + (pop_wr - 0.5))
        e_pop = wr_r - pop_wr
        e = (1.0 - e_pop_weight) * e_self + e_pop_weight * e_pop
        e_hat = (n_r / (n_r + prior)) * e
        if n_r >= min_games and e_hat > 0:
            score = e_hat * math.sqrt(n_r) * (pick_ratio ** beta)
            if best is None or score > best["score"]:
                best = {"role": role, "row": r, "pick_ratio": pick_ratio, "score": score}

    def _result(kind: str, row: dict, ratio: float, score: float) -> dict:
        return {"kind": kind, "role": row["role"], "row": row, "ratio": ratio,
                "score": score, "tvd": tvd, "overall": p0}

    if main["share"] >= loyal_override_share and main["win_rate"] < main_pop_wr:
        return _result("loyal", main, main_ratio, 0.0)

    qualified_main = (
        main_ratio >= 1.4
        and main["share"] >= 0.25
        and main["win_rate"] >= main_pop_wr
        and (main["win_rate"] - p0) > -0.02
    )
    strong_alt = best is not None and best["role"] != main_role and best["score"] >= override_score
    if qualified_main and not strong_alt:
        main_score = best["score"] if (best is not None and best["role"] == main_role) else 0.0
        return _result("top", main, main_ratio, main_score)

    if everyone_share and tvd <= tvd_thresh and (best is None or best["score"] < allround_score):
        return _result("allrounder", main, main_ratio, 0.0)

    if best is not None and best["score"] >= score_thresh:
        if best["role"] == main_role or best["pick_ratio"] >= 1.3:
            kind = "top"
        elif best["pick_ratio"] < 1.0:
            kind = "hidden"
        else:
            kind = "play_more"
        return _result(kind, best["row"], best["pick_ratio"], best["score"])

    if main["share"] >= loyal_share:
        return _result("top" if main["win_rate"] >= main_pop_wr else "loyal", main, main_ratio, 0.0)
    if everyone_share and tvd <= tvd_thresh:
        return _result("allrounder", main, main_ratio, 0.0)
    return _result("most", main, main_ratio, 0.0)


def percentile_from_hist(hist: dict[int, int], games: int) -> float:
    """Share of players with strictly fewer games than ``games``."""
    total = sum(hist.values())
    if not total:
        return 0.0
    keys = sorted(hist)
    fewer = sum(hist[k] for k in keys[: bisect.bisect_left(keys, games)])
    return fewer / total


def _minute_metrics(st: dict, duration_sec: float) -> tuple[float, float, float, float]:
    """Per-minute champion damage, healing, damage absorbed (taken + mitigated), minions."""
    mins = max(float(duration_sec) / 60.0, 1.0)
    f = lambda key: float(st.get(key) or 0)  # noqa: E731
    return (f("total_damage_dealt_to_champions") / mins, f("total_heal") / mins,
            (f("total_damage_taken") + f("damage_self_mitigated")) / mins,
            (f("total_minions_killed") + f("neutral_minions_killed")) / mins)


# Per-minute line used for "你比其他人多 X%": each of the player's games is
# compared with the population mean *on the same champion*, so a support
# player is not praised for healing more than the average (mostly non-healer)
# player.  deaths is lower-is-better.
EDGE_KEYS = ("dmg", "heal", "tank", "cs", "kills", "assists", "cc", "deaths")
EDGE_WORDS = {"dmg": "輸出", "heal": "補血", "tank": "承受傷害", "cs": "吃兵", "kills": "擊殺",
              "assists": "助攻", "cc": "控場", "deaths": "死亡"}


def multi_kill(st: dict) -> int:
    """largest_multi_kill, 0 when missing or garbage."""
    m = int(st.get("largest_multi_kill") or 0)
    return m if 0 <= m <= 5 else 0


def _edge_metrics(st: dict, duration_sec: float) -> tuple[float, ...] | None:
    mins = float(duration_sec or 0) / 60.0
    f = lambda key: float(st.get(key) or 0)  # noqa: E731
    vals = (f("total_damage_dealt_to_champions"), f("total_heal"),
            f("total_damage_taken") + f("damage_self_mitigated"),
            f("total_minions_killed") + f("neutral_minions_killed"),
            f("kills"), f("assists"), f("time_ccing_others"), f("deaths"))
    if mins < 5 or any(not (0.0 <= v <= SANE_STAT_MAX) for v in vals):
        return None
    return tuple(v / mins for v in vals)


# --- 單場評分 (1–10) ------------------------------------------------------------
# Each stat is divided by the mean of the 10 players in that same game, so a
# bloody 60-kill brawl and a 10-minute stomp (items not finished, damage low
# for everyone) are judged against their own lobby.  Weighted line kills >
# assists > damage > damage absorbed > healing = crowd control > minions,
# minus deaths, blended with kill participation.  Ratios are shrunk toward 1
# by a fixed prior (a quarter of a typical player's total), so a 2-kill
# 10-minute stomp cannot make 3x the lobby by luck.  A leftover length slope
#   m(t) = 1 - beta * (t - t0)
# (either sign) is fitted so short and long games reach the top equally.
COMBO_PRIOR_GAMES, COMBO_MIN_GAMES = 20, 3
RATING_WEIGHTS = {"kills": 0.26, "assists": 0.20, "damage": 0.16, "tank": 0.10, "cs": 0.04, "deaths": -0.18,
                  "heal": 0.08, "cc": 0.08}
RATING_KP_WEIGHT = 0.25           # share of the score that is kill participation; the rest is the weighted line
# Display curve: population percentile of (performance + win bonus) -> score.
# Bell-shaped: the average game is 5 and every point above 6 is rarer than the
# one below it (6-7 holds 14% of games, 7-8 10%, 8-9 6%, 9+ 5%).
RATING_CURVE = ((0.0, 1.0), (0.01, 1.3), (0.05, 2.0), (0.15, 3.0), (0.30, 4.0), (0.50, 5.0),
                (0.65, 6.0), (0.79, 7.0), (0.89, 8.0), (0.95, 9.0), (0.99, 9.7), (1.0, 10.0))
RATING_WIN_SD = 1.0               # a win is worth this many robust SDs of the performance score
RATING_QUANTILES = 401
_RATING_COLS = ("kills", "assists", "damage", "tank", "cs", "deaths", "heal", "cc")
_NCOL = len(_RATING_COLS) + 2     # + kill participation + minutes
SANE_STAT_MAX = 1e9               # int32 stats can wrap negative after runaway augment loops


# Added to both the player's total and the lobby mean: a quarter of the
# average Mayhem player's total (2026-12 sample of 118k games).
_LOBBY_PRIOR = (3.0, 6.8, 12170.0, 27990.0, 11.4, 3.0, 3364.0, 9.0)


def _box(st: dict) -> tuple[float, ...]:
    f = lambda key: float(st.get(key) or 0)  # noqa: E731
    return (f("kills"), f("assists"), f("total_damage_dealt_to_champions"),
            f("total_damage_taken") + f("damage_self_mitigated"),
            f("total_minions_killed") + f("neutral_minions_killed"), f("deaths"),
            f("total_heal"), f("time_ccing_others"))


def lobby_rating_rows(parts: list, duration_sec: float) -> dict[str, tuple[float, ...]]:
    """puuid -> rating row for every player of one game; {} for remakes or corrupt stats.

    Row = (kills, assists, damage, tank, cs, deaths, heal, cc), each as
    (player + prior) / (lobby mean + prior), then kill participation (share
    of the team's kills), then minutes.
    """
    ps = [p for p in parts if isinstance(p, dict) and p.get("puuid")]
    mins = float(duration_sec or 0) / 60.0
    boxes = [_box(p.get("stats") or {}) for p in ps]
    if mins < 5 or len(ps) < 2 or any(not (0.0 <= v <= SANE_STAT_MAX) for b in boxes for v in b):
        return {}
    n = len(_RATING_COLS)
    mean = [sum(b[i] for b in boxes) / len(boxes) + _LOBBY_PRIOR[i] for i in range(n)]
    team_kills: dict = defaultdict(float)
    for p, b in zip(ps, boxes):
        team_kills[p.get("teamId")] += b[0]
    return {p["puuid"]: (*((b[i] + _LOBBY_PRIOR[i]) / mean[i] for i in range(n)),
                         min((b[0] + b[1]) / max(team_kills[p.get("teamId")], 1.0), 1.5), mins)
            for p, b in zip(ps, boxes)}


def _duration_rank_weight(duration_sec: float | int | None) -> float:
    """Soft ramp (0.65 at 5 min -> 1.0 at 12+ min) so 8-9 min stomps do not
    crowd out full-length carry games when picking the signature game."""
    mins = float(duration_sec or 0) / 60.0
    if mins >= 12.0:
        return 1.0
    return 0.65 + 0.35 * max(0.0, (mins - 5.0) / 7.0)


def _rating_raw(X, beta: float, t0: float, center: dict | None = None, scale: dict | None = None):
    import numpy as np

    X = np.asarray(X, dtype=float).reshape(-1, _NCOL)
    m = np.clip(1.0 - beta * (X[:, -1] - t0), 0.2, None)
    cols = {c: X[:, i] * m for i, c in enumerate(_RATING_COLS)}
    cols["kp"] = X[:, -2]
    if center is None:
        center = {c: float(np.median(v)) for c, v in cols.items()}
        scale = {c: float(max((np.quantile(v, .75) - np.quantile(v, .25)) / 1.349, 1e-6)) for c, v in cols.items()}
    z = {c: np.clip((v - center[c]) / scale[c], -3.0, 4.0) for c, v in cols.items()}
    line = sum(w * z[c] for c, w in RATING_WEIGHTS.items())
    return (1 - RATING_KP_WEIGHT) * line + RATING_KP_WEIGHT * z["kp"], center, scale


def fit_rating(X, wins=None) -> dict:
    """Fit length slope, standardisation and the 1–10 map on population rows.

    ``wins`` (0/1 per row) adds the win bonus before the percentile table.
    """
    import numpy as np

    X = np.asarray(X, dtype=float).reshape(-1, _NCOL)
    w = np.zeros(len(X)) if wins is None else np.asarray(wins, dtype=float).reshape(-1)
    t = X[:, -1]
    t0 = float(np.median(t))
    # The card shows a player's *best* game, so fairness is judged in the tail:
    # every length quintile should supply its share (20%) of the top-1% games.
    # Lobby ratios still favour short games a little (few kills, big swings);
    # the slope may go negative to pull them back.
    edges = np.quantile(t, [0.2, 0.4, 0.6, 0.8])
    bucket = np.searchsorted(edges, t)
    best = None
    for beta in np.linspace(-0.06, 0.06, 25):
        S, center, scale = _rating_raw(X, float(beta), t0)
        top = S >= np.quantile(S, 0.99)
        share = np.array([top[bucket == b].mean() for b in range(5)]) / top.mean()
        loss = float(np.sum(np.log(np.clip(share, 1e-3, None)) ** 2))
        if best is None or loss < best[0]:
            best = (loss, float(beta), center, scale, S, share)
    _, beta, center, scale, S, share = best
    bonus = RATING_WIN_SD * float(max((np.quantile(S, .75) - np.quantile(S, .25)) / 1.349, 1e-6))
    q = np.quantile(S + bonus * w, np.linspace(0, 1, RATING_QUANTILES))
    return {"beta": beta, "t0": t0, "center": center, "scale": scale, "win_bonus": bonus,
            "q": [round(float(x), 5) for x in q],
            "n": int(len(X)), "length_corr": float(np.corrcoef(S, t)[0, 1]),
            "top1_share_by_length_quintile": [round(float(x), 3) for x in share]}


def game_rating(row: tuple[float, ...], params: dict, *, win: bool = False, clip: bool = True) -> float:
    """1–10 game rating; clip=False lets games past either end of the table keep their order."""
    import numpy as np

    S, _, _ = _rating_raw(row, params["beta"], params["t0"], params["center"], params["scale"])
    T = float(S[0]) + params["win_bonus"] * bool(win)
    q = params["q"]
    pctl = float(np.interp(T, q, np.linspace(0, 1, len(q))))
    xs, ys = zip(*RATING_CURVE)
    v = float(np.interp(pctl, xs, ys))
    return v if clip else v + max(0.0, T - q[-1]) + min(0.0, T - q[0])


def compute_wrapped(
    con: sqlite3.Connection,
    resolved: Resolved,
    *,
    since_ms: int = DEFAULT_SINCE_MS,
    queue_id: int = QUEUE_MAYHEM,
    champ_meta: dict[str, dict] | None = None,
    min_duo_games: int = 5,
    rating: dict | None = None,
    patch_len: dict | None = None,
) -> WrappedStats:
    champ_meta = champ_meta or {}
    pu = resolved.puuid
    timeline = con.execute(
        "SELECT created_ms, game_id FROM game_participants "
        "WHERE puuid = ? AND created_ms >= ? AND queue_id = ? ORDER BY created_ms, game_id",
        (pu, since_ms, queue_id),
    ).fetchall()

    games = wins = seconds = streak = best_streak = 0
    k_sum = d_sum = a_sum = 0
    first_ms = last_ms = 0
    riot_id = resolved.riot_id
    champ = defaultdict(lambda: [0, 0])     # cid -> [games, wins]
    aug = defaultdict(lambda: [0, 0])
    role = Counter()
    month = Counter()
    weekday = Counter()
    hour = Counter()
    icon = None
    duo = defaultdict(lambda: [0, 0, "", defaultdict(lambda: [0, 0.0, 0])])  # puuid -> [games, wins, riotId, {their champ: [games, rating sum, rated games]}]
    best_game: dict | None = None
    best_damage: dict | None = None
    best_rated: dict | None = None
    items = Counter()
    combo = defaultdict(lambda: [0, 0])     # (cid, augment) -> [games, wins]
    pair = defaultdict(lambda: [0, 0])      # (augment, augment), sorted ids -> [games, wins]
    rm = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])  # tag -> [games, dmg, heal, tank, cs] per-minute sums
    best_tank: dict | None = None
    best_heal: dict | None = None
    side = {100: [0, 0], 200: [0, 0]}
    em = defaultdict(lambda: [0, [0.0] * len(EDGE_KEYS)])  # cid -> [games, per-minute sums]
    tv = Counter()
    longest: dict | None = None
    champ_best: dict[str, dict] = {}       # cid -> that champion's highest-rated game
    rel_len = [0.0, 0]

    for created_ms, game_id in timeline:
        g = con.execute(
            "SELECT blue_wins, duration_sec, participants_private_json, "
            + ("patch" if patch_len else "NULL") + " FROM games WHERE game_id = ?",
            (game_id,),
        ).fetchone()
        if not g or not g[2]:
            continue
        parts = json.loads(g[2])
        me = next((p for p in parts if isinstance(p, dict) and p.get("puuid") == pu), None)
        if me is None or me.get("teamId") not in (100, 200):
            continue
        win = (g[0] == 1) == (me["teamId"] == 100)
        side[me["teamId"]][0] += 1
        side[me["teamId"]][1] += win
        games += 1
        wins += win
        seconds += int(g[1] or 0)
        if (rl := _rel_length(g[3], g[1], patch_len)) is not None:
            rel_len[0] += rl
            rel_len[1] += 1
        first_ms = first_ms or int(created_ms)
        last_ms = int(created_ms)
        riot_id = me.get("riotId") or riot_id
        streak = streak + 1 if win else 0
        best_streak = max(best_streak, streak)
        when = datetime.fromtimestamp(created_ms / 1000)
        month[when.strftime("%Y-%m")] += 1
        weekday[when.weekday()] += 1
        hour[when.hour] += 1
        icon = me.get("profileIcon") if me.get("profileIcon") is not None else icon

        cid = str(me.get("championId"))
        champ[cid][0] += 1
        champ[cid][1] += win
        tags = (champ_meta.get(cid) or {}).get("tags") or []
        if tags:
            role[tags[0]] += 1
        for a in me.get("augments") or []:
            aug[str(a)][0] += 1
            aug[str(a)][1] += win
            combo[(cid, str(a))][0] += 1
            combo[(cid, str(a))][1] += win
        mine = sorted({str(a) for a in me.get("augments") or [] if a})
        for i, a in enumerate(mine):
            for b in mine[i + 1:]:
                pair[(a, b)][0] += 1
                pair[(a, b)][1] += win
        items.update({int(i) for i in (me.get("items") or []) if i})

        st = me.get("stats") or {}
        k, d, a_ = int(st.get("kills") or 0), int(st.get("deaths") or 0), int(st.get("assists") or 0)
        k_sum, d_sum, a_sum = k_sum + k, d_sum + d, a_sum + a_
        dmg = int(st.get("total_damage_dealt_to_champions") or 0)
        if tags and g[1]:
            m = _minute_metrics(st, g[1])
            row = rm[tags[0]]
            row[0] += 1
            for i, v in enumerate(m, 1):
                row[i] += v
        one = {"champion_id": cid, "kills": k, "deaths": d, "assists": a_, "damage": dmg, "win": win}
        tank = int(st.get("total_damage_taken") or 0) + int(st.get("damage_self_mitigated") or 0)
        heal = int(st.get("total_heal") or 0)
        if 0 <= tank <= SANE_STAT_MAX and (best_tank is None or tank > best_tank["value"]):
            best_tank = {**one, "value": tank}
        if 0 <= heal <= SANE_STAT_MAX and (best_heal is None or heal > best_heal["value"]):
            best_heal = {**one, "value": heal}
        if (e := _edge_metrics(st, g[1])) is not None:
            row_e = em[cid]
            row_e[0] += 1
            row_e[1] = [x + y for x, y in zip(row_e[1], e)]
        multi = multi_kill(st)
        tv["pentas"] += multi >= 5
        tv["quadras"] += multi == 4
        tv["first_bloods"] += bool(st.get("first_blood_kill"))
        tv["kills"] += k
        tv["deaths"] += d
        tv["cc_sec"] += int(st.get("time_ccing_others") or 0) if 0 <= int(st.get("time_ccing_others") or 0) < 10_000 else 0
        tv["late_night"] += when.hour < 5
        if g[1] and (longest is None or g[1] > longest["seconds"]):
            longest = {"champion_id": cid, "seconds": int(g[1]), "win": win}
        if best_damage is None or dmg > best_damage["damage"]:
            best_damage = one
        lobby = lobby_rating_rows(parts, g[1]) if rating else {}
        row_r = lobby.get(pu)
        r = game_rating(row_r, rating, win=win, clip=False) if row_r is not None else None
        r_rank = (r * _duration_rank_weight(g[1])) if r is not None else 0.0
        if r is not None and (best_rated is None or r_rank > best_rated["_raw"]):
            best_rated = {**one, "_raw": r_rank, "rating": round(min(10.0, max(1.0, r)), 1)}
        # A win beats any loss (a "best game" that was lost reads wrong on a card),
        # then rated beats unrated, then duration-weighted rating, kills, damage.
        rank = (win, r is not None, r_rank, k, dmg)
        if cid not in champ_best or rank > champ_best[cid]["_rank"]:
            champ_best[cid] = {
                **one, "_rank": rank, "rating": round(min(10.0, max(1.0, r)), 1) if r is not None else None,
                "tank": tank if 0 <= tank <= SANE_STAT_MAX else None,
                "heal": heal if 0 <= heal <= SANE_STAT_MAX else None,
                "multi": multi_kill(st), "seconds": int(g[1] or 0), "created_ms": int(created_ms),
                "items": [int(i) for i in (me.get("items") or []) if i],
                "augments": [str(a) for a in (me.get("augments") or []) if a],
                "per_minute": list(e) if (e := _edge_metrics(st, g[1])) is not None else None,
            }
        if best_game is None or (k, dmg) > (best_game["kills"], best_game["damage"]):
            best_game = {"champion_id": cid, "kills": k, "deaths": d, "assists": a_, "damage": dmg,
                         "win": win, "created_ms": int(created_ms), "game_id": str(game_id)}

        for p in parts:
            if (isinstance(p, dict) and p.get("teamId") == me["teamId"]
                    and p.get("puuid") and p.get("puuid") != pu):
                row = duo[p["puuid"]]
                row[0] += 1
                row[1] += win
                row[2] = p.get("riotId") or row[2]
                ch = row[3][str(p.get("championId"))]
                ch[0] += 1
                if (tr := lobby.get(p["puuid"])) is not None:
                    ch[1] += min(10.0, max(1.0, game_rating(tr, rating, win=bool(win))))
                    ch[2] += 1

    def ranked(src, key):
        return [{key: k, "games": v[0], "wins": v[1], "win_rate": v[1] / v[0]}
                for k, v in sorted(src.items(), key=lambda kv: (-kv[1][0], -kv[1][1]))]

    # Games and win rate together: every pair starts as if it had COMBO_PRIOR_GAMES
    # games at the player's own win rate (50%: 3-0 -> 57%, 8-3 -> 58%), so a
    # combo played often beats a three-game streak.
    p0 = wins / games if games else 0.5
    best_combo = max((((v[1] + COMBO_PRIOR_GAMES * p0) / (v[0] + COMBO_PRIOR_GAMES), v[0], v[1], cid_, a)
                      for (cid_, a), v in combo.items() if v[0] >= COMBO_MIN_GAMES), default=None)
    worst_combo = min((((v[1] + COMBO_PRIOR_GAMES * p0) / (v[0] + COMBO_PRIOR_GAMES), -v[0], v[1], cid_, a)
                       for (cid_, a), v in combo.items() if v[0] >= COMBO_MIN_GAMES), default=None)
    if worst_combo and best_combo and worst_combo[3:] == best_combo[3:]:
        worst_combo = None
    aug_pairs = sorted(((v[1] + COMBO_PRIOR_GAMES * p0) / (v[0] + COMBO_PRIOR_GAMES), v[0], v[1], a, b)
                       for (a, b), v in pair.items() if v[0] >= COMBO_MIN_GAMES)[::-1][:20]
    if best_rated:
        best_rated.pop("_raw", None)
    duo_best = max(((v[0], v[1], v[2]) for v in duo.values() if v[0] >= min_duo_games), default=None)
    def duo_face(champs_: dict) -> tuple[str | None, str | None]:
        """Teammate's most-played class with this player, and that class's
        representative champion: games x rating (shrunk to 5 over 3 games)."""
        by_class: Counter = Counter()
        for c, v in champs_.items():
            by_class[(((champ_meta or {}).get(c) or {}).get("tags") or [None])[0]] += v[0]
        top = next((t for t, _ in by_class.most_common() if t), None)
        best = max(((v[0] * (v[1] + 3 * 5.0) / (v[2] + 3), c) for c, v in champs_.items()
                    if top is None or (((champ_meta or {}).get(c) or {}).get("tags") or [None])[0] == top),
                   default=(0, None))[1]
        return top, best

    duos = sorted(((v[0], v[1], v[2], *duo_face(v[3])) for v in duo.values() if v[0] >= min_duo_games),
                  key=lambda t: (-t[0], -t[1]))
    fav_cid = max(champ.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0] if champ else None
    fav_best = champ_best.get(fav_cid) if fav_cid else None
    if fav_best:
        fav_best = {k_: v_ for k_, v_ in fav_best.items() if k_ != "_rank"}
    busiest = month.most_common(1)
    return WrappedStats(
        riot_id=riot_id, first_ms=first_ms, last_ms=last_ms, games=games, wins=wins,
        seconds_played=seconds,
        champions=ranked(champ, "champion_id"),
        augments=ranked(aug, "augment_id"),
        roles=[{"role": r, "games": n, "share": n / games} for r, n in role.most_common()] if games else [],
        best_duo=({"riot_id": duo_best[2], "games": duo_best[0], "wins": duo_best[1],
                   "win_rate": duo_best[1] / duo_best[0]} if duo_best else None),
        longest_win_streak=best_streak,
        best_game=best_game,
        busiest_month=({"month": busiest[0][0], "games": busiest[0][1]} if busiest else None),
        busiest_weekday=({"weekday": weekday.most_common(1)[0][0], "games": weekday.most_common(1)[0][1]} if weekday else None),
        busiest_hour=({"hour": hour.most_common(1)[0][0], "games": hour.most_common(1)[0][1]} if hour else None),
        profile_icon=int(icon) if icon is not None else None,
        best_damage=best_damage,
        best_rated=best_rated,
        items=[{"item_id": i, "games": n} for i, n in items.most_common()],
        best_combo=({"champion_id": best_combo[3], "augment_id": best_combo[4], "games": best_combo[1],
                     "wins": best_combo[2], "win_rate": best_combo[2] / best_combo[1]} if best_combo else None),
        role_metrics={t: {"games": r[0], "dmg": r[1] / r[0], "heal": r[2] / r[0], "tank": r[3] / r[0], "cs": r[4] / r[0]}
                      for t, r in rm.items() if r[0]},
        best_tank=best_tank,
        best_heal=best_heal,
        worst_combo=({"champion_id": worst_combo[3], "augment_id": worst_combo[4], "games": -worst_combo[1],
                      "wins": worst_combo[2], "win_rate": worst_combo[2] / -worst_combo[1]} if worst_combo else None),
        edge_means=_edge_sums_to_means(em),
        fav_best_game=fav_best,
        duos=[{"riot_id": rid, "games": n, "wins": w, "win_rate": w / n, "class": t, "champion_id": c}
              for n, w, rid, t, c in duos],
        aug_pairs=[{"augments": [a, b], "games": n, "wins": w, "win_rate": w / n} for _, n, w, a, b in aug_pairs],
        trivia={**tv, "side": {"blue": side[100], "red": side[200]}, "longest": longest},
        avg_kda=({"kills": k_sum / games, "deaths": d_sum / games, "assists": a_sum / games} if games else None),
        length_rel=rel_len[0] / rel_len[1] if rel_len[1] else None,
    )


def _edge_sums_to_means(em: dict) -> dict:
    """cid -> [games, per-minute sums] into cid -> [games, *per-minute means]."""
    return {cid: [n, *(x / n for x in sums)] for cid, (n, sums) in em.items() if n}


def edge_vs_population(edge_means: dict, champ_ref: dict, *, min_games: int = 20,
                       min_ref_games: int = 30) -> list[dict]:
    """Every EDGE_KEYS metric vs the same-champion population, biggest lead first.

    expected = the population per-minute mean of each champion, weighted by how
    often this player played it; edge = mine / expected - 1 (deaths: inverted).
    """
    n_tot, mine, exp = 0, [0.0] * len(EDGE_KEYS), [0.0] * len(EDGE_KEYS)
    for cid, row in edge_means.items():
        ref = champ_ref.get(cid)
        if not ref or ref[0] < min_ref_games:
            continue
        n = row[0]
        n_tot += n
        for i in range(len(EDGE_KEYS)):
            mine[i] += n * row[1 + i]
            exp[i] += n * ref[1 + i]
    if n_tot < min_games:
        return []
    out = []
    for i, key in enumerate(EDGE_KEYS):
        if exp[i] <= 0:
            continue
        edge = (1 - mine[i] / exp[i]) if key == "deaths" else (mine[i] / exp[i] - 1)
        out.append({"metric": key, "word": EDGE_WORDS[key], "edge": edge, "games": n_tot})
    return sorted(out, key=lambda r: -r["edge"])


# --- "職業" (play-style class) -------------------------------------------------
# Raw "most-played role" makes almost everyone a Fighter, because Fighters are the
# biggest champion pool.  Instead the class is the role where this player's share
# sits highest *relative to other players*: the role with the top percentile.
# The per-role reference distribution comes from a random sample of players and
# is cached, so each card only does a bisect.

def role_share_distribution(
    con: sqlite3.Connection,
    cache_path: Path,
    champ_meta: dict[str, dict],
    *,
    since_ms: int = DEFAULT_SINCE_MS,
    prismatic: frozenset[str] | set[str] = frozenset(),
    patch_len: dict | None = None,
    n_players: int = 2000,
    min_games: int = 30,
    scan_games: int = 300_000,
    seed: int = 0,
    max_age_h: float = 24.0 * 7,
) -> dict:
    """{"dist": {role: sorted shares}, "metrics": {role: per-minute means}, "rating": fit_rating params}.

    dist: tag shares over a random sample of players with >= min_games in the
    scanned window; metrics: per-game means of ``_minute_metrics`` for every
    participant on a champion of that class, the "同職業平均" reference;
    rating: the 1–10 game-rating fit on every participant of every 3rd game.
    """
    try:
        if time.time() - cache_path.stat().st_mtime < max_age_h * 3600:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if data.get("since_ms") == since_ms and data.get("v") == 9:
                return {"dist": data["dist"], "metrics": data["metrics"], "rating": data["rating"],
                        "champ": data["champ"], "badges": data["badges"]}
    except (OSError, ValueError, KeyError):
        pass
    import random
    from array import array

    # One sequential pass over the newest games (random rowid probes on the
    # 400 GB file took >40 min); per-player tag counts inside that window.
    roles = sorted({(m.get("tags") or ["?"])[0] for m in champ_meta.values()})
    hi = con.execute("SELECT max(rowid) FROM games").fetchone()[0] or 0
    per: dict[str, Counter] = {}
    msum = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0])   # games, 4 per-minute sums, wins
    rating_rows = array("d")
    rating_wins = array("b")
    pmean: dict[str, list] = {}    # puuid -> [games, *EDGE_KEYS per-minute sums, minutes, *BADGE_EXTRA sums]
    csum: dict[str, list] = defaultdict(lambda: [0, [0.0] * len(EDGE_KEYS)])
    for n_game, (blob, dur, blue_wins, patch) in enumerate(con.execute(
        "SELECT participants_private_json, duration_sec, blue_wins, patch FROM games WHERE rowid > ? AND queue_id = ? "
        "AND created_ms >= ? AND participants_private_json IS NOT NULL",
        (hi - scan_games, QUEUE_MAYHEM, since_ms),
    )):
        parts = json.loads(blob)
        lobby = lobby_rating_rows(parts, dur) if n_game % 3 == 0 else {}
        for p in parts:
            if not isinstance(p, dict) or not p.get("puuid"):
                continue
            if lobby:
                rr = lobby.get(p["puuid"])
                if rr is not None:
                    rating_rows.extend(rr)
                    rating_wins.append(int((blue_wins == 1) == (p.get("teamId") == 100)))
            if dur and (e := _edge_metrics(p.get("stats") or {}, dur)) is not None:
                row_c = csum[str(p.get("championId"))]
                row_c[0] += 1
                row_c[1] = [x + y for x, y in zip(row_c[1], e)]
                pm = pmean.get(p["puuid"])
                if pm is None:
                    pm = pmean[p["puuid"]] = array("d", bytes(8 * (len(EDGE_KEYS) + 2 + len(BADGE_EXTRA))))
                pm[0] += 1
                for i, v in enumerate(e, 1):
                    pm[i] += v
                pm[len(EDGE_KEYS) + 1] += dur / 60.0
                _add_badge_extra(pm, len(EDGE_KEYS) + 2, p, dur, patch, blue_wins, prismatic, patch_len)
            tags = (champ_meta.get(str(p.get("championId"))) or {}).get("tags") or []
            if tags:
                per.setdefault(p["puuid"], Counter())[tags[0]] += 1
                if dur:
                    row = msum[tags[0]]
                    row[0] += 1
                    for i, v in enumerate(_minute_metrics(p.get("stats") or {}, dur), 1):
                        row[i] += v
                    row[5] += int((blue_wins == 1) == (p.get("teamId") == 100))
    eligible = [c for c in per.values() if sum(c.values()) >= min_games]
    rng = random.Random(seed)
    if len(eligible) > n_players:
        eligible = rng.sample(eligible, n_players)
    rows: list[dict[str, float]] = []
    for c in eligible:
        n = sum(c.values())
        rows.append({r: round(c[r] / n, 4) for r in roles})
    sampled = len(rows)
    dist = {r: sorted(row[r] for row in rows) for r in roles}
    metrics = {t: {"games": r[0], "dmg": r[1] / r[0], "heal": r[2] / r[0], "tank": r[3] / r[0], "cs": r[4] / r[0],
                   "win_rate": r[5] / r[0]}
               for t, r in msum.items() if r[0]}
    rating = fit_rating(rating_rows, rating_wins)
    champ = _edge_sums_to_means(csum)
    badges = _badge_reference(pmean, rng, prismatic)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"v": 9, "since_ms": since_ms, "built_at": int(time.time()), "n": sampled,
                               "dist": dist, "metrics": metrics, "rating": rating, "champ": champ,
                               "badges": badges, "rows": rows}), encoding="utf-8")
    os.replace(tmp, cache_path)
    return {"dist": dist, "metrics": metrics, "rating": rating, "champ": champ, "badges": badges}


# --- 稱號 (badge) ------------------------------------------------------------
# One playful title, compared with players with >= BADGE_MIN_GAMES games in the
# reference window.  Tiers go in order: a tier-1 stat that clears the bar wins
# over any tier-2 stat, however extreme.  Within a tier the highest percentile
# wins.  "low" badges count from the bottom.  Game length is relative to each
# game's patch mean (games got ~2 min longer over the year).
BADGE_MIN_GAMES, BADGE_KEEP = 10, 5000
BADGE_TIER_PCTL = {1: 0.85, 2: 0.85, 3: 0.85}
BADGE_PCTL_STEPS = (0.85, 0.75, 0.70)
BADGE_POOL_MIN_GAMES = 15
BADGE_ITEM_MIN_RATE = 0.30     # item badges also need the item in this share of the player's games
BADGE_RED_MIN_GAMES = 30
BADGE_RED_PRIOR = 10           # red-side win rate shrunk toward 50% by this many games
BADGE_ITEMS = {"collector": (6676, "蒐集者"), "heartsteel": (3084, "雄心之鋼"),
               "rabadon": (3089, "死亡之帽"), "hubris": (126697, "傲慢")}
BADGE_EXTRA = ("len_rel", "len_n", "k", "d", "a", "aug_known", "aug_prism", "red_g", "red_w",
               *(f"it_{k}" for k in BADGE_ITEMS))
BADGES = (  # (tier, metric, side, title, sentence: {top} = top-x%, {pct} = beats-x%, {rate} = own %)
    (1, "kills", "high", "人頭 KING", "你的擊殺數是前 {top}%"),
    (1, "assists", "high", "助攻狂魔", "你的助攻數是前 {top}%"),
    (1, "tank", "high", "人肉沙包", "你吃下的傷害是前 {top}%"),
    (1, "dmg", "high", "輸出機器", "你的輸出是前 {top}%"),
    (2, "heal", "high", "行走救護車", "你的補血是前 {top}%"),
    (2, "length_rel", "low", "速戰速決", "你的對局比 {pct}% 的人還短"),
    (2, "length_rel", "high", "不要 G", "你的對局比 {pct}% 的人還長"),
    (2, "kda", "high", "明哲保身", "你的 KDA 是前 {top}%"),
    (2, "cs", "high", "沿路吃兵", "你的吃兵數是前 {top}%"),
    (2, "cc", "high", "控場大師", "你的控場時間是前 {top}%"),
    (3, "prismatic", "high", "質變獵人", "你選稜彩增幅的比例是前 {top}%"),
    (3, "it_collector", "high", "收割專家", "你 {rate}% 的對局都有出蒐集者"),
    (3, "it_heartsteel", "high", "木魚大師", "你 {rate}% 的對局都有出雄心之鋼"),
    (3, "it_rabadon", "high", "滿裝法師", "你 {rate}% 的對局都有出死亡之帽"),
    (3, "it_hubris", "high", "心高氣傲", "你 {rate}% 的對局都有出傲慢"),
    (3, "red", "high", "紅方大師", "你的紅方勝率是前 {top}%"),
    (3, "champ_pool", "high", "英雄海", "同場次下你玩過的英雄數是前 {top}%"),
)


def prismatic_augments(augs: dict) -> list[str]:
    """Prismatic augment ids from tier-list ``augs`` (rarity kPrismatic)."""
    return sorted(k for k, v in (augs or {}).items() if (v or {}).get("rarity") == "kPrismatic")


def _add_badge_extra(pm, off: int, p: dict, dur, patch, blue_wins, prismatic, patch_len) -> None:
    ix = {k: off + i for i, k in enumerate(BADGE_EXTRA)}
    if (rl := _rel_length(patch, dur, patch_len)) is not None:
        pm[ix["len_rel"]] += rl
        pm[ix["len_n"]] += 1
    st = p.get("stats") or {}
    pm[ix["k"]] += float(st.get("kills") or 0)
    pm[ix["d"]] += float(st.get("deaths") or 0)
    pm[ix["a"]] += float(st.get("assists") or 0)
    if prismatic:
        for a in p.get("augments") or []:
            if a:
                pm[ix["aug_known"]] += 1
                pm[ix["aug_prism"]] += str(a) in prismatic
    if p.get("teamId") == 200:
        pm[ix["red_g"]] += 1
        pm[ix["red_w"]] += blue_wins == 0
    have = {int(i) for i in (p.get("items") or []) if i}
    for k, (item_id, _name) in BADGE_ITEMS.items():
        pm[ix[f"it_{k}"]] += item_id in have


def _shrunk_red(games: float, wins: float) -> float:
    return (wins + BADGE_RED_PRIOR / 2) / (games + BADGE_RED_PRIOR)


def _badge_reference(pmean: dict, rng, prismatic=frozenset()) -> dict:
    """metric -> sorted per-player values (players with >= BADGE_MIN_GAMES games)."""
    rows = [v for v in pmean.values() if v[0] >= BADGE_MIN_GAMES]
    if len(rows) > BADGE_KEEP:
        rows = rng.sample(rows, BADGE_KEEP)
    out = {k: sorted(round(r[1 + i] / r[0], 4) for r in rows) for i, k in enumerate(EDGE_KEYS)}
    off = len(EDGE_KEYS) + 2
    x = {k: off + i for i, k in enumerate(BADGE_EXTRA)}
    out["length_rel"] = sorted(round(r[x["len_rel"]] / r[x["len_n"]], 4) for r in rows if r[x["len_n"]])
    out["kda"] = sorted(round((r[x["k"]] + r[x["a"]]) / max(r[x["d"]], 1.0), 3) for r in rows)
    out["prismatic"] = sorted(round(r[x["aug_prism"]] / r[x["aug_known"]], 4) for r in rows if r[x["aug_known"]])
    out["red"] = sorted(round(_shrunk_red(r[x["red_g"]], r[x["red_w"]]), 4) for r in rows)
    for k in BADGE_ITEMS:
        out[f"it_{k}"] = sorted(round(r[x[f"it_{k}"]] / r[0], 4) for r in rows)
    out["prismatic_ids"] = sorted(prismatic)
    return out


def player_means(edge_means: dict, games: int, seconds: int) -> dict:
    """This player's per-minute means over all champions, plus mean game length."""
    n = sum(r[0] for r in edge_means.values())
    out = {k: sum(r[0] * r[1 + i] for r in edge_means.values()) / n for i, k in enumerate(EDGE_KEYS)} if n else {}
    if games:
        out["length"] = seconds / games / 60.0
    return out


def player_badge_stats(stats: "WrappedStats", ref: dict | None, *, pool_ref: dict | None = None) -> dict:
    """Every BADGES metric for one player, on the same scale as ``_badge_reference``."""
    mine = player_means(stats.edge_means, stats.games, stats.seconds_played)
    mine.pop("length", None)
    if stats.length_rel is not None:
        mine["length_rel"] = stats.length_rel
    if stats.avg_kda:
        k = stats.avg_kda
        mine["kda"] = (k["kills"] + k["assists"]) / max(k["deaths"], 1.0 / max(stats.games, 1))
    prismatic = set((ref or {}).get("prismatic_ids") or ())
    picks = sum(a["games"] for a in stats.augments)
    if prismatic and picks:
        mine["prismatic"] = sum(a["games"] for a in stats.augments if str(a["augment_id"]) in prismatic) / picks
    red_g, red_w = ((stats.trivia or {}).get("side") or {}).get("red") or (0, 0)
    if red_g >= BADGE_RED_MIN_GAMES:
        mine["red"] = _shrunk_red(red_g, red_w)
    if stats.games:
        have = {int(i["item_id"]): i["games"] for i in stats.items}
        for k, (item_id, _name) in BADGE_ITEMS.items():
            rate = have.get(item_id, 0) / stats.games
            if rate >= BADGE_ITEM_MIN_RATE:
                mine[f"it_{k}"] = rate
    if pool_ref and stats.games >= BADGE_POOL_MIN_GAMES:
        pe = champ_pool_edge(stats.games, len(stats.champions), pool_ref)
        if pe is not None:
            mine["champ_pool"] = pe["percentile"]
    return mine


def pick_badge(mine: dict, ref: dict | None) -> dict | None:
    """{title, text, metric, percentile, tier} for the most extreme stat of the first
    tier that clears 85%, stepping down to 75% then 70% across tiers, or None."""
    tiers = sorted(BADGE_TIER_PCTL)
    for cutoff in BADGE_PCTL_STEPS:
        for tier in tiers:
            best = None
            for t, metric, side, title, sentence in BADGES:
                if t != tier or metric not in mine:
                    continue
                if metric == "champ_pool":
                    pctl = float(mine[metric])
                else:
                    dist = (ref or {}).get(metric)
                    if not dist:
                        continue
                    below = bisect.bisect_left(dist, mine[metric]) / len(dist)
                    pctl = below if side == "high" else 1.0 - bisect.bisect_right(dist, mine[metric]) / len(dist)
                if pctl >= cutoff and (best is None or pctl > best["percentile"]):
                    top = max(1, math.ceil(round((1 - pctl) * 100, 6)))
                    best = {"title": title, "metric": metric, "percentile": pctl, "tier": tier,
                            "text": sentence.format(top=top, pct=min(99, int(pctl * 100)),
                                                    rate=min(100, round(mine[metric] * 100)))}
            if best:
                return best
    return None


def pick_fallback_badge(stats: "WrappedStats", champs: dict[str, dict], *, prior: int = 5) -> dict | None:
    """Social / best-champion fallback badge when no stat badge clears the 70% floor."""
    g = stats.games
    duos = stats.duos or []
    if g >= 15 and len(duos) >= 2:
        s0, s1 = duos[0]["games"] / g, duos[1]["games"] / g
        if s1 >= 0.15 and (s0 + s1) >= 0.40:
            return {"title": "朋友王", "metric": "duos_multi", "percentile": 0.0, "tier": 4,
                    "text": "你總是跟一群朋友一起排大亂鬥"}
    if g >= 15 and len(duos) >= 1:
        s0 = duos[0]["games"] / g
        s1 = duos[1]["games"] / g if len(duos) >= 2 else 0.0
        if s0 >= 0.30 and s1 < 0.15:
            return {"title": "出生入死", "metric": "duos_one", "percentile": 0.0, "tier": 4,
                    "text": f"你 {round(s0 * 100)}% 的對局都跟同一位夥伴並肩作戰"}
    if g >= 20 and not duos:
        return {"title": "獨行俠", "metric": "duos_solo", "percentile": 0.0, "tier": 4,
                "text": "獨來獨往，靠自己打完這一年"}

    known = [c for c in (stats.champions or []) if c["champion_id"] in champs]
    pool = known[:3]
    if not pool:
        return None
    max_g = max(c["games"] for c in pool) or 1

    def _score(c: dict) -> tuple[float, int]:
        pop = (champs[c["champion_id"]].get("rawWr") or 0.5)
        shrunk_wr = (c["wins"] + prior * pop) / (c["games"] + prior)
        return (shrunk_wr + 0.08 * (c["games"] / max_g), c["games"])

    best = max(pool, key=_score)
    cname = champs[best["champion_id"]]["name"]
    return {"title": f"{cname}大師", "metric": "best_champ", "percentile": 0.0, "tier": 4,
            "text": f"你的{cname}是今年最拿手的招牌英雄"}


def everyone_role_share(champ_meta: dict[str, dict]) -> dict[str, float]:
    """Population pick share per primary role, from tier-list champion game counts."""
    tag_games: Counter = Counter()
    for m in champ_meta.values():
        if m.get("tags") and m.get("g"):
            tag_games[m["tags"][0]] += m["g"]
    total = sum(tag_games.values())
    return {t: g / total for t, g in tag_games.items()} if total else {}


def role_badge(verdict: dict | None, class_rows: list[dict]) -> dict | None:
    """Profile badge derived from the classes-card verdict, so both never disagree.

    Returns {kind, role} where kind is "player" (X玩家), "hidden" (隱藏X) or
    "allrounder" (全能玩家, role kept only for stat/colour choices, no icon).
    play_more is advice, not identity, so its badge falls back to the main role.
    """
    if not verdict:
        return None
    kind = verdict["kind"]
    if kind == "allrounder":
        return {"kind": "allrounder", "role": verdict["role"]}
    if kind == "hidden":
        return {"kind": "hidden", "role": verdict["role"]}
    if kind == "play_more" and class_rows:
        return {"kind": "player", "role": class_rows[0]["role"]}
    return {"kind": "player", "role": verdict["role"]}


# --- 英雄池 vs 同場次玩家 --------------------------------------------------------
# More games always means more distinct champions, so "你玩過 78 隻" is only
# meaningful next to players with a similar game count.  The reference comes
# from the pooled participants parquet (pid, champ per game; a training
# artifact, so its window can lag games.db); players are bucketed on a log
# scale of their game count.
POOL_BIN_BASE = 1.15


def _pool_bin(games: int) -> int:
    import math

    return int(round(math.log(max(games, 1)) / math.log(POOL_BIN_BASE)))


def champ_pool_reference(participants_glob: str, cache_path: Path, *, max_age_h: float = 24.0 * 7,
                         keep_per_bin: int = 1000, seed: int = 0) -> dict | None:
    """{"bins": {bin: sorted distinct-champion counts}, "range_ms": [lo, hi], "players": n}."""
    files = sorted(glob.glob(participants_glob))
    if not files:
        return None
    src = files[-1]
    try:
        if time.time() - cache_path.stat().st_mtime < max_age_h * 3600:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if data.get("v") == 1 and data.get("source") == Path(src).name:
                return data
    except (OSError, ValueError):
        pass
    import numpy as np
    import pyarrow.parquet as pq

    t = pq.read_table(src, columns=["created_ms", "pid", "champ"])  # project: the file also holds item lists
    pid = t["pid"].to_numpy().astype(np.int64)
    champ = t["champ"].to_numpy().astype(np.int64)
    ms = t["created_ms"].to_numpy()
    games = np.bincount(pid)
    pairs = np.unique(pid * 10_000 + champ)
    uniq = np.bincount(pairs // 10_000, minlength=len(games))
    played = np.nonzero(games)[0]
    rng = np.random.default_rng(seed)
    bins: dict[str, list[int]] = {}
    b_of = np.array([_pool_bin(int(g)) for g in games[played]])
    for b in np.unique(b_of):
        vals = uniq[played[b_of == b]]
        if len(vals) > keep_per_bin:
            vals = rng.choice(vals, keep_per_bin, replace=False)
        bins[str(int(b))] = sorted(int(v) for v in vals)
    data = {"v": 1, "source": Path(src).name, "built_at": int(time.time()), "players": int(len(played)),
            "range_ms": [int(ms.min()), int(ms.max())], "bins": bins}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, cache_path)
    return data


def champ_pool_edge(games: int, distinct: int, ref: dict | None, *, min_players: int = 100) -> dict | None:
    """Distinct champions vs the median of players with a similar game count."""
    if not ref or games <= 0:
        return None
    b = _pool_bin(games)
    peers: list[int] = []
    for width in range(0, 4):  # widen until enough peers
        peers = [v for k in range(b - width, b + width + 1) for v in ref["bins"].get(str(k), [])]
        if len(peers) >= min_players:
            break
    if len(peers) < min_players:
        return None
    peers.sort()
    median = peers[len(peers) // 2]
    return {"median": median, "edge": distinct / max(median, 1) - 1,
            "percentile": bisect.bisect_left(peers, distinct) / len(peers), "peers": len(peers)}
