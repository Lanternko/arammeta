"""One estimated first Legendary per Weapon of Destiny game, from final slots."""
from collections import Counter, defaultdict
from math import sqrt

from .item_families import DESTINY_FOLLOWUP_EXCLUSIONS, STACKED_ITEM_IDS

METHOD = "firstEligibleFinalSlot_v1"
MIN_GAMES = 150


def eligible_items(legendary_ids):
    return {iid: STACKED_ITEM_IDS.get(iid, iid) for iid in legendary_ids
            if iid not in DESTINY_FOLLOWUP_EXCLUSIONS}


def fold_choices(rows, eligible, loads):
    # No purchase events or upgrade flag. Never sort inventory or infer from
    # the unordered set of held items. Only the six equipment slots qualify.
    choices, companions = Counter(), Counter()
    for blue_wins, raw in rows:
        if not raw or "3081" not in raw:
            continue
        for player in loads(raw):
            if 3081 not in (player.get("augments") or []):
                continue
            cid, team = player.get("championId"), player.get("teamId")
            if not cid or team not in (100, 200):
                continue
            slots = (player.get("itemSlots") or [])[:6]
            held = list(dict.fromkeys(eligible[i] for i in slots if i in eligible))
            if not held:
                continue
            first = held[0]
            won = int((team == 100) == bool(blue_wins))
            choices[cid, first, len(held), won] += 1
            for other in held[1:]:
                companions[cid, first, other, len(held), won] += 1
    return choices, companions


def _lower(wr, n):
    """Wilson lower endpoint, used for ordering only."""
    z = 1.96
    return (wr + z*z/(2*n) - z*sqrt((wr*(1-wr) + z*z/(4*n))/n)) / (1 + z*z/n)


def rank_choices(counts, baselines, add_followups):
    choices, companions = counts
    totals = Counter()
    # Preserve the existing item-count strata contract for follow-up scoring.
    cells = defaultdict(lambda: [0] * 28)
    for (cid, iid, k, won), n in choices.items():
        totals[cid] += n
        cell = cells[cid, iid]
        cell[4*k+2] += n * won
        cell[4*k+3] += n
    groups = defaultdict(list)
    for (cid, iid), cell in cells.items():
        n = sum(cell[3::4])
        if n < MIN_GAMES or cid not in baselines:
            continue
        wr = sum(cell[2::4]) / n
        groups[cid].append(dict(item_id=iid, share=n/totals[cid], wr=wr,
                                lift=wr-baselines[cid], lcb=_lower(wr, n)-baselines[cid]))

    picks = {}
    for cid, entries in groups.items():
        # Keep popular positive choices, with a conservative performance bonus.
        entries.sort(key=lambda x: (-x["share"], x["item_id"]))
        viable = [x for x in entries if x["share"] >= .08 and x["lift"] > 0]
        # Without a qualifying positive pick, show the most common choice
        # as descriptive evidence only (no recommendation badge).
        top = max(viable, key=lambda x: x["share"] * (1 + 4 * max(0, x["lcb"])),
                  default=entries[0])
        pick = dict(top, items=entries[:8], method=METHOD, baseline=baselines[cid], common_only=not viable)
        others = [x for x in viable if x is not top and x["lcb"] > 0]
        if others:
            pick["alt"] = max(others, key=lambda x: x["lcb"])
        picks[cid] = pick

    pairs = defaultdict(lambda: [0] * 28)
    for (cid, first, other, k, won), n in companions.items():
        if cid in picks and picks[cid]["item_id"] == first:
            pair = pairs[cid, first, other]
            pair[4*k+2] += n * won
            pair[4*k+3] += n
    add_followups(picks, cells, pairs)
    return picks
