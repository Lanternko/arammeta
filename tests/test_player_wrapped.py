import json
import sqlite3

import pytest

from aram_nn.lcu import player_wrapped as pw


def _db():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE games (game_id TEXT PRIMARY KEY, blue_wins INTEGER, duration_sec INTEGER,"
                " participants_private_json TEXT)")
    con.execute("CREATE TABLE game_participants (puuid TEXT, created_ms INTEGER, game_id TEXT, queue_id INTEGER,"
                " PRIMARY KEY (puuid, created_ms, game_id)) WITHOUT ROWID")
    return con


def _add(con, gid, ms, blue_wins, me_team, champ, augs, kills, mate="mate", queue=2400):
    parts = [
        {"puuid": "me", "riotId": "Me#TW", "teamId": me_team, "championId": champ, "augments": augs,
         "stats": {"kills": kills, "deaths": 2, "assists": 3, "total_damage_dealt_to_champions": 1000}},
        {"puuid": mate, "riotId": f"{mate}#TW", "teamId": me_team, "championId": 1},
        {"puuid": "foe", "riotId": "Foe#TW", "teamId": 300 - me_team, "championId": 2},
    ]
    con.execute("INSERT INTO games VALUES (?,?,?,?)", (gid, blue_wins, 600, json.dumps(parts)))
    for p in parts:
        con.execute("INSERT INTO game_participants VALUES (?,?,?,?)", (p["puuid"], ms, gid, queue))


def test_compute_wrapped_counts_wins_by_team_and_aggregates():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    _add(con, "g1", t + 1, 1, 100, 10, [7, 8], 5)    # blue wins, I'm blue -> win
    _add(con, "g2", t + 2, 1, 200, 10, [7], 9)       # blue wins, I'm red -> loss
    _add(con, "g3", t + 3, 0, 200, 20, [9], 1)       # red wins -> win
    _add(con, "g0", t - 1, 1, 100, 30, [], 99)       # before window: ignored
    _add(con, "a1", t + 4, 1, 100, 30, [], 99, queue=450)  # other queue: ignored
    meta = {"10": {"tags": ["Mage"]}, "20": {"tags": ["Tank"]}}
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"), champ_meta=meta, min_duo_games=2)
    assert (s.games, s.wins) == (3, 2)
    assert s.champions[0] == {"champion_id": "10", "games": 2, "wins": 1, "win_rate": 0.5}
    assert s.augments[0]["augment_id"] == "7" and s.augments[0]["games"] == 2
    assert s.roles[0]["role"] == "Mage"
    assert s.best_game["kills"] == 9
    assert s.best_duo == {"riot_id": "mate#TW", "games": 3, "wins": 2, "win_rate": 2 / 3}
    assert s.longest_win_streak == 1
    assert s.seconds_played == 1800


def test_resolve_falls_back_to_recent_scan_case_insensitively():
    con = _db()
    _add(con, "g1", pw.DEFAULT_SINCE_MS, 1, 100, 10, [], 1)
    r = pw.resolve_riot_id(con, "Me#TW")
    assert (r.puuid, r.source) == ("me", "recent-scan")
    with pytest.raises(pw.PlayerNotFound):
        pw.resolve_riot_id(con, "Nobody#TW")
    with pytest.raises(ValueError):
        pw.resolve_riot_id(con, "no-tag")
    with pytest.raises(ValueError):
        pw.resolve_riot_id(con, "Me#")


def test_resolve_ignores_spaces_fullwidth_and_bidi_chars():
    con = _db()
    parts = [
        {"puuid": "bush", "riotId": "Hide on bush#TW", "teamId": 100, "championId": 10, "augments": [],
         "stats": {"kills": 1, "deaths": 1, "assists": 1, "total_damage_dealt_to_champions": 1000}},
        {"puuid": "foe", "riotId": "Foe#TW", "teamId": 200, "championId": 2},
    ]
    con.execute("INSERT INTO games VALUES (?,?,?,?)", ("g_space", 1, 600, json.dumps(parts)))
    for q in (
        "Hideonbush#TW",
        "HIDE ON BUSH#tw",
        "Hide  on  bush#TW",
        "Hide on bush＃TW",
        "\u2066Hide on bush\u2069#TW\u200b",
    ):
        r = pw.resolve_riot_id(con, q)
        assert (r.puuid, r.riot_id, r.source) == ("bush", "Hide on bush#TW", "recent-scan")


def test_percentile_counts_players_with_fewer_games():
    hist = {1: 50, 10: 30, 100: 20}
    assert pw.percentile_from_hist(hist, 1) == 0.0
    assert pw.percentile_from_hist(hist, 10) == 0.5
    assert pw.percentile_from_hist(hist, 500) == 1.0
    assert pw.percentile_from_hist({}, 5) == 0.0


def _population(seed=0, n=4000):
    """Lobby-ratio rows: eight stats around 1.0 (the lobby mean), kill participation, minutes."""
    import numpy as np
    rng = np.random.default_rng(seed)
    rows = []
    for mins in rng.uniform(12, 28, n):
        r = rng.lognormal(0.0, 0.45, 8)
        rows.append((*r, float(rng.beta(4, 4)), mins))
    return rows


def test_rating_scale_is_anchored_and_ordered():
    params = pw.fit_rating(_population())
    base = (1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5, 20.0)
    mid = pw.game_rating(base, params)
    assert 4.0 <= mid <= 6.0
    # kills > assists > damage, deaths count against you
    assert pw.game_rating((1.5, *base[1:]), params) > pw.game_rating((1.0, 1.5, *base[2:]), params) > mid
    assert pw.game_rating((*base[:5], 2.0, *base[6:]), params) < mid
    assert pw.game_rating((5, 5, 5, 5, 5, 0, 5, 5, 1.0, 20.0), params) == 10.0
    assert pw.game_rating((0, 0, 0, 0, 0, 5, 0, 0, 0.0, 20.0), params) == 1.0
    assert all(0.4 < x < 2.5 for x in params["top1_share_by_length_quintile"])


def _lobby(my_kills=3, my_damage=9000, bad=False):
    me = {"puuid": "me", "teamId": 100, "stats": {"kills": my_kills, "deaths": 1, "assists": 4,
                                                   "total_damage_dealt_to_champions": -5 if bad else my_damage}}
    rest = [{"puuid": f"p{i}", "teamId": 100 if i < 4 else 200,
             "stats": {"kills": 3, "deaths": 3, "assists": 4, "total_damage_dealt_to_champions": 9000}} for i in range(9)]
    return [me, *rest]


def test_lobby_rating_rows_compare_against_the_same_game():
    row = pw.lobby_rating_rows(_lobby(), 900)["me"]
    assert row[0] == 1.0 and row[2] == 1.0                   # average kills / damage in this lobby
    assert row[8] == (3 + 4) / 15                              # kill participation: team took 15 kills
    hot = pw.lobby_rating_rows(_lobby(my_kills=12), 900)["me"]
    assert hot[0] > 2.0                                     # shrunk toward 1 by the prior
    assert pw.lobby_rating_rows(_lobby(), 120) == {}           # remake
    assert pw.lobby_rating_rows(_lobby(bad=True), 900) == {}   # corrupt stats


def test_best_rated_game_beats_lucky_kda():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    _add(con, "g1", t + 1, 1, 100, 10, [], 20)   # 20/2/3
    _add(con, "g2", t + 2, 1, 100, 10, [], 0)    # 0/2/3
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"), rating=pw.fit_rating(_population()))
    assert s.best_rated["kills"] == 20 and 1.0 <= s.best_rated["rating"] <= 10.0


def test_best_combo_weighs_games_and_win_rate():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    n = 0
    def play(champ, aug, wins, losses):
        nonlocal n
        for w in [1] * wins + [0] * losses:
            n += 1
            _add(con, f"g{n}", t + n, w, 100, champ, [aug], 1)
    play(10, 7, 2, 0)     # 2-0: too few games
    play(20, 8, 15, 5)    # 15-5 staple
    play(30, 9, 3, 2)     # 3-2
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"))
    assert (s.best_combo["champion_id"], s.best_combo["augment_id"]) == ("20", "8")
    assert (s.best_combo["games"], s.best_combo["wins"]) == (20, 15)
    play(40, 6, 1, 9)     # 1-9: clearly the worst
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"))
    assert (s.worst_combo["champion_id"], s.worst_combo["games"], s.worst_combo["wins"]) == ("40", 10, 1)


def test_fav_best_game_and_duos():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    _add(con, "g1", t + 1, 1, 100, 10, [7], 3, mate="a")
    _add(con, "g2", t + 2, 1, 100, 10, [8], 12, mate="a")   # best game on the most-played champion
    _add(con, "g3", t + 3, 0, 100, 20, [9], 30, mate="b")   # more kills, but another champion
    _add(con, "g4", t + 4, 0, 100, 10, [9], 40, mate="c")   # most kills on it, but a loss
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"), min_duo_games=1)
    fb = s.fav_best_game
    assert (fb["champion_id"], fb["kills"], fb["augments"], fb["seconds"]) == ("10", 12, ["8"], 600)
    assert "_rank" not in fb
    assert [(d["riot_id"], d["games"], d["wins"]) for d in s.duos][:1] == [("a#TW", 2, 2)]


def test_aug_pairs_rank_by_shrunk_win_rate():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    n = 0
    def play(augs, wins, losses):
        nonlocal n
        for w in [1] * wins + [0] * losses:
            n += 1
            _add(con, f"g{n}", t + n, w, 100, 10, augs, 1)
    play([7, 8], 2, 0)        # 2-0: too few games
    play([9, 8], 12, 3)       # 12-3, stored order does not matter
    play([5, 6], 3, 7)
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"))
    top = s.aug_pairs[0]
    assert (top["augments"], top["games"], top["wins"]) == (["8", "9"], 15, 12)
    assert ["7", "8"] not in [p["augments"] for p in s.aug_pairs]


def test_side_win_rates_and_edge_vs_same_champion():
    con = _db()
    t = pw.DEFAULT_SINCE_MS
    for i in range(30):  # blue 15 games all won, red 15 games all lost
        _add(con, f"g{i}", t + i, 1, 100 if i < 15 else 200, 10, [], 9)
    s = pw.compute_wrapped(con, pw.Resolved("me", "Me#TW", "test"))
    assert s.trivia["side"] == {"blue": [15, 15], "red": [15, 0]}
    # 9 kills / 10 min = 0.9 per minute vs a 0.6 same-champion mean: +50% 擊殺
    ref = {"10": [100, 100.0, 0.0, 0.0, 0.0, 0.6, 0.3, 0.0, 0.2]}
    top = pw.edge_vs_population(s.edge_means, ref)[0]
    assert top["metric"] == "kills" and abs(top["edge"] - 0.5) < 1e-9


def test_champ_pool_edge_compares_players_with_similar_game_counts():
    ref = {"bins": {str(pw._pool_bin(200)): [70] * 60 + [80] * 60, str(pw._pool_bin(20)): [15] * 200}}
    e = pw.champ_pool_edge(200, 88, ref)
    assert e["median"] == 80 and round(e["edge"], 2) == 0.10
    assert pw.champ_pool_edge(5000, 100, ref) is None   # no peers anywhere near


def test_rating_s_curve_centres_on_five_and_rewards_wins():
    import numpy as np
    pop = _population()
    params = pw.fit_rating(pop, [i % 2 for i in range(len(pop))])
    scores = sorted(pw.game_rating(r, params, win=bool(i % 2)) for i, r in enumerate(pop))
    assert 4.5 < float(np.median(scores)) < 5.5
    base = (1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5, 20.0)
    assert pw.game_rating(base, params, win=True) > pw.game_rating(base, params) + 1.0
    # beyond the table the clipped score stays 10 but the raw value still ranks
    hi = (5, 5, 5, 5, 5, 0, 5, 5, 1.0, 20.0)
    assert pw.game_rating(hi, params, win=True) == 10.0
    assert pw.game_rating(hi, params, win=True, clip=False) > pw.game_rating(hi, params, clip=False)


def test_pick_badge_tiers_beat_extremes():
    u = [i / 100 for i in range(100)]
    ref = {"kills": u, "kda": u, "length_rel": [0.8 + i / 250 for i in range(100)], "it_rabadon": u}
    # tier 1 above the bar wins even when a tier-2 stat is more extreme
    b = pw.pick_badge({"kills": 0.90, "kda": 0.99, "length_rel": 0.8}, ref)
    assert b["title"] == "人頭 KING" and b["tier"] == 1 and b["text"] == "你的擊殺數是前 10%"
    # no tier-1 stat high enough: the most extreme tier-2 stat
    b = pw.pick_badge({"kills": 0.5, "kda": 0.96, "length_rel": 0.8}, ref)
    assert b["title"] == "速戰速決" and b["text"] == "你的對局比 99% 的人還短"
    b = pw.pick_badge({"kills": 0.5, "kda": 0.96, "length_rel": 1.0}, ref)
    assert b["title"] == "明哲保身" and b["text"] == "你的 KDA 是前 4%"
    # tier 3 item badge quotes the player's own rate
    b = pw.pick_badge({"kills": 0.5, "kda": 0.5, "it_rabadon": 0.9}, ref)
    assert b["title"] == "滿裝法師" and b["text"] == "你 90% 的對局都有出死亡之帽"
    assert pw.pick_badge({"kills": 0.5, "kda": 0.5}, ref) is None


def test_player_badge_stats_from_wrapped_stats():
    st = pw.WrappedStats(riot_id="a#b", first_ms=0, last_ms=0, games=40, wins=20, seconds_played=40 * 1200)
    st.avg_kda = {"kills": 8.0, "deaths": 4.0, "assists": 12.0}
    st.augments = [{"augment_id": "1", "games": 30}, {"augment_id": "2", "games": 10}]
    st.items = [{"item_id": 3089, "games": 20}, {"item_id": 6676, "games": 4}]
    st.trivia = {"side": {"blue": [10, 5], "red": [30, 20]}}
    st.length_rel = 0.95
    mine = pw.player_badge_stats(st, {"prismatic_ids": ["2"]})
    assert mine["kda"] == 5.0 and mine["prismatic"] == 0.25 and mine["length_rel"] == 0.95
    assert mine["it_rabadon"] == 0.5 and "it_collector" not in mine  # 10% is below the item bar
    assert abs(mine["red"] - 25 / 40) < 1e-9


def test_pick_badge_step_down_champ_pool_and_fallbacks():
    u = [i / 100 for i in range(100)]
    ref = {"kills": u, "kda": u, "it_rabadon": u}
    # 85% T3 beats 78% T1 because the 85% pass checks all tiers before stepping down
    b = pw.pick_badge({"kills": 0.78, "it_rabadon": 0.88}, ref)
    assert b["title"] == "滿裝法師"
    # Nothing >= 85%: 75% pass picks T1 over 72% T2
    b = pw.pick_badge({"kills": 0.78, "kda": 0.72}, ref)
    assert b["title"] == "人頭 KING"
    # Nothing >= 75%: 70% pass picks T2
    b = pw.pick_badge({"kills": 0.60, "kda": 0.72}, ref)
    assert b["title"] == "明哲保身"
    # Normalized champ_pool percentile works directly without ref['champ_pool']
    b = pw.pick_badge({"kills": 0.60, "champ_pool": 0.90}, ref)
    assert b["title"] == "英雄海"

    champs = {
        "55": {"name": "卡特蓮娜", "rawWr": 0.48},
        "141": {"name": "慨影", "rawWr": 0.50},
    }
    # 朋友王: >= 2 duos with strong multi-queue share
    st_friends = pw.WrappedStats(riot_id="a#b", first_ms=0, last_ms=0, games=100, wins=50, seconds_played=100000)
    st_friends.duos = [{"games": 30}, {"games": 20}]
    assert pw.pick_fallback_badge(st_friends, champs)["title"] == "朋友王"

    # 出生入死: dedicated single duo
    st_one = pw.WrappedStats(riot_id="a#b", first_ms=0, last_ms=0, games=100, wins=50, seconds_played=100000)
    st_one.duos = [{"games": 45}, {"games": 8}]
    assert pw.pick_fallback_badge(st_one, champs)["title"] == "出生入死"

    # 獨行俠: no duos with >= 20 games
    st_solo = pw.WrappedStats(riot_id="a#b", first_ms=0, last_ms=0, games=30, wins=15, seconds_played=30000)
    st_solo.duos = []
    assert pw.pick_fallback_badge(st_solo, champs)["title"] == "獨行俠"

    # 最強英雄保底: <英雄名>大師 (when duos don't trigger 朋友王/出生入死/獨行俠)
    st_champ = pw.WrappedStats(riot_id="a#b", first_ms=0, last_ms=0, games=100, wins=50, seconds_played=100000)
    st_champ.duos = [{"games": 12}]
    st_champ.champions = [
        {"champion_id": "141", "games": 11, "wins": 6},
        {"champion_id": "55", "games": 9, "wins": 7},
    ]
    assert pw.pick_fallback_badge(st_champ, champs)["title"] == "卡特蓮娜大師"


def _load_build_wrapped_search():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "build_wrapped_search.py"
    spec = importlib.util.spec_from_file_location("build_wrapped_search", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_build_wrapped_search_collects_styles_and_metadata(tmp_path):
    bws = _load_build_wrapped_search()
    for style in ("lilac", "hextech", "glass-a"):
        for card in bws.CARD_ORDER:
            (tmp_path / f"Alice_TW1-{style}-{card}.png").write_bytes(b"png")
    (tmp_path / "Alice_TW1-hextech-profile.html").write_text(
        '<div class="pname">Alice</div><div class="tag">#TW1</div>'
        '<div class="persona">人頭 KING</div>',
        encoding="utf-8",
    )
    (tmp_path / "Alice_TW1-hextech-classes.html").write_text(
        '<div class="card classes"><div class="ttl">你是隱藏的法師玩家</div></div>',
        encoding="utf-8",
    )

    (tmp_path / "Alice_TW1-hextech-hero.html").write_text(
        '<div class="card hero">\n    <div class="kick">我的本命英雄</div>\n    <div class="ttl">犽宿</div>',
        encoding="utf-8",
    )

    players_default = bws.collect(tmp_path, None)
    assert len(players_default) == 1
    assert players_default[0]["style"] == "lilac"
    assert players_default[0]["cards"] == [f"Alice_TW1-lilac-{c}.png" for c in bws.CARD_ORDER]

    players_hex = bws.collect(tmp_path, "hextech")
    assert players_hex == [{
        "name": "Alice",
        "tag": "TW1",
        "style": "hextech",
        "persona": "人頭 KING",
        "class_title": "你是隱藏的法師玩家",
        "hero": "犽宿",
        "cards": [f"Alice_TW1-hextech-{c}.png" for c in bws.CARD_ORDER],
    }]

    players_glass = bws.collect(tmp_path, "glass-a")
    assert players_glass[0]["style"] == "glass-a"
    assert players_glass[0]["persona"] == ""
    assert players_glass[0]["class_title"] == ""


def test_build_wrapped_search_writes_og_and_share_controls(tmp_path, monkeypatch):
    import sys

    bws = _load_build_wrapped_search()
    for card in bws.CARD_ORDER:
        (tmp_path / f"Bob_TW2-hextech-{card}.png").write_bytes(b"png")
    (tmp_path / "Bob_TW2-hextech-profile.html").write_text(
        '<div class="pname">Bob</div><div class="tag">#TW2</div>'
        '<div class="chip badge">速戰速決</div>',
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", ["build_wrapped_search.py", str(tmp_path), "--style", "hextech"])
    assert bws.main() == 0

    out_html = (tmp_path / "index.html").read_text(encoding="utf-8")
    for needle in (
        'property="og:type" content="website"',
        'property="og:title"',
        'property="og:description"',
        'property="og:url" content="https://arammeta.com/wrapped"',
        'name="twitter:card" content="summary_large_image"',
        'property="og:image" content="https://arammeta.com/wrapped/og.png?v=',
        'id="copy-btn"',
        'id="save-btn"',
        'id="share-menu"',
        'id="share-copy-img"',
        'id="share-copy-link"',
        'id="share-save-all"',
        '僅限台港澳伺服器',
        '#tw2',
        'cleanInput',
        'isComposing',
    ):
        assert needle in out_html

    m = bws.re.search(r'<script id="manifest" type="application/json">(.*?)</script>', out_html, bws.re.S)
    assert m is not None
    manifest = json.loads(m.group(1))
    assert manifest[0]["name"] == "Bob"
    assert manifest[0]["tag"] == "TW2"
    assert manifest[0]["persona"] == "速戰速決"
    assert manifest[0]["cards"] == [f"Bob_TW2-hextech-{c}.png" for c in bws.CARD_ORDER]


_POP_SHARE = {
    "Fighter": 0.23, "Mage": 0.24, "Marksman": 0.22,
    "Tank": 0.14, "Assassin": 0.09, "Support": 0.08,
}
_POP_WR = {r: 0.50 for r in _POP_SHARE}


def _rows(counts: dict[str, tuple[int, int]]) -> list[dict]:
    tot = sum(g for g, _ in counts.values())
    return sorted(
        [{"role": r, "games": g, "wins": w, "win_rate": w / g, "share": g / tot}
         for r, (g, w) in counts.items()],
        key=lambda r: (-r["games"], -r["wins"]),
    )


def test_pick_role_verdict_covers_all_kinds_and_sample_floor():
    # Qualified high-pick main (>=1.4x, >=25%, >=pop_wr) -> top, even when secondary is strong
    pinky_like = _rows({"Fighter": (58, 30), "Marksman": (33, 13), "Tank": (31, 16),
                        "Mage": (27, 18), "Assassin": (19, 9), "Support": (9, 6)})
    v = pw.pick_role_verdict(pinky_like, _POP_SHARE, _POP_WR)
    assert (v["kind"], v["role"]) == ("top", "Fighter")

    # High-pick main below pop_wr loses to strong low-pick role -> hidden
    rana_like = _rows({"Fighter": (82, 33), "Mage": (37, 20), "Tank": (35, 16),
                       "Marksman": (23, 12), "Support": (15, 7), "Assassin": (13, 7)})
    v = pw.pick_role_verdict(rana_like, _POP_SHARE, _POP_WR)
    assert (v["kind"], v["role"]) == ("hidden", "Mage")

    # Strong secondary role with pick_ratio >= 1.0 (and < 1.3) -> play_more
    play_more = _rows({"Fighter": (90, 40), "Tank": (33, 16), "Marksman": (25, 8),
                       "Assassin": (22, 13), "Mage": (24, 10)})
    v = pw.pick_role_verdict(play_more, _POP_SHARE, _POP_WR)
    assert (v["kind"], v["role"]) == ("play_more", "Assassin")

    # Small-sample 5-0 does not win; strong 40-game role wins instead
    small_sample = _rows({"Fighter": (60, 26), "Mage": (40, 24), "Tank": (30, 15),
                          "Assassin": (5, 5), "Marksman": (25, 11)})
    v = pw.pick_role_verdict(small_sample, _POP_SHARE, _POP_WR)
    assert v["role"] == "Mage"

    # Loyal fallback (45%-55%, sub-pop WR, no strong secondary) & override (>=55%, sub-pop WR)
    loyal_fb = _rows({"Fighter": (48, 22), "Mage": (24, 11), "Marksman": (20, 9), "Tank": (8, 4)})
    assert pw.pick_role_verdict(loyal_fb, _POP_SHARE, _POP_WR)["kind"] == "loyal"
    loyal_ovr = _rows({"Fighter": (115, 53), "Mage": (25, 16), "Tank": (30, 14), "Marksman": (30, 13)})
    v = pw.pick_role_verdict(loyal_ovr, _POP_SHARE, _POP_WR)
    assert (v["kind"], v["role"]) == ("loyal", "Fighter")

    # Balanced shares with no standout -> allrounder; skewed shares with no standout -> most
    balanced = _rows({"Mage": (24, 12), "Fighter": (23, 12), "Marksman": (22, 11),
                      "Tank": (14, 7), "Assassin": (9, 4), "Support": (8, 4)})
    assert pw.pick_role_verdict(balanced, _POP_SHARE, _POP_WR)["kind"] == "allrounder"
    skewed_flat = _rows({"Tank": (40, 19), "Mage": (35, 17), "Fighter": (25, 12)})
    assert pw.pick_role_verdict(skewed_flat, _POP_SHARE, _POP_WR)["kind"] == "most"


def test_pick_role_verdict_allrounder_priority():
    # Balanced player (tvd <= 0.20) with only a mild edge (0.16 <= score < 0.30) -> allrounder
    mild_balanced = _rows({"Mage": (48, 26), "Fighter": (46, 23), "Marksman": (44, 22),
                           "Tank": (28, 14), "Assassin": (18, 9), "Support": (16, 8)})
    v_mild = pw.pick_role_verdict(mild_balanced, _POP_SHARE, _POP_WR)
    assert 0.16 <= (48 / 63 * (26 / 48 - 0.5) * (48 ** 0.5)) < 0.30
    assert v_mild["kind"] == "allrounder"

    # Balanced player with a genuinely strong standout (score >= 0.30) keeps the standout role
    strong_balanced = _rows({"Mage": (48, 28), "Fighter": (46, 23), "Marksman": (44, 22),
                             "Tank": (28, 14), "Assassin": (18, 9), "Support": (16, 8)})
    v_strong = pw.pick_role_verdict(strong_balanced, _POP_SHARE, _POP_WR)
    assert (v_strong["kind"], v_strong["role"]) == ("top", "Mage")
    assert v_strong["score"] >= 0.30


def test_role_badge_follows_verdict():
    from aram_nn.site.wrapped_cards import badge_label

    def badge(counts):
        rows = _rows(counts)
        return pw.role_badge(pw.pick_role_verdict(rows, _POP_SHARE, _POP_WR), rows)

    # top -> X玩家
    b = badge({"Fighter": (58, 30), "Marksman": (33, 13), "Tank": (31, 16),
               "Mage": (27, 18), "Assassin": (19, 9), "Support": (9, 6)})
    assert badge_label(b) == "戰士玩家"
    # hidden -> 隱藏X
    b = badge({"Fighter": (82, 33), "Mage": (37, 20), "Tank": (35, 16),
               "Marksman": (23, 12), "Support": (15, 7), "Assassin": (13, 7)})
    assert badge_label(b) == "隱藏法師"
    # play_more is advice, badge keeps the main role
    b = badge({"Fighter": (90, 40), "Tank": (33, 16), "Marksman": (25, 8),
               "Assassin": (22, 13), "Mage": (24, 10)})
    assert (b["kind"], badge_label(b)) == ("player", "戰士玩家")
    # allrounder -> 全能玩家
    b = badge({"Mage": (24, 12), "Fighter": (23, 12), "Marksman": (22, 11),
               "Tank": (14, 7), "Assassin": (9, 4), "Support": (8, 4)})
    assert (b["kind"], badge_label(b)) == ("allrounder", "全能玩家")
    assert pw.role_badge(None, []) is None


def test_everyone_role_share_uses_primary_tag_games():
    meta = {"1": {"tags": ["Mage", "Support"], "g": 30}, "2": {"tags": ["Tank"], "g": 10}, "3": {"tags": []}}
    assert pw.everyone_role_share(meta) == {"Mage": 0.75, "Tank": 0.25}

