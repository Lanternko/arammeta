import json
from collections import Counter
from aram_nn.site.destiny_choices import eligible_items, fold_choices, rank_choices


def test_exclusive_slots_and_conditional_companions():
    eligible = eligible_items({3003, 3040, 6657, 226668, 3089})
    def row(slots, team=100, aug=3081):
        return dict(championId=13, teamId=team, augments=[aug],
                    itemSlots=slots, items=[3089, 6657])

    raw = json.dumps([
        row([0, 3020, 226668, 3003, 3040, 6657]),
        row([6657, 3040], 200),
        row([3089], aug=10), row([]), row([0]*6 + [6657]),
    ])
    choices, pairs = fold_choices([(1, raw)], eligible, json.loads)
    assert choices == Counter({(13, 3040, 2, 1): 1, (13, 6657, 2, 0): 1})
    assert pairs == Counter({(13, 3040, 6657, 2, 1): 1, (13, 6657, 3040, 2, 0): 1})


def test_share_includes_rare_choices_and_lift_uses_all_games_baseline():
    choices = Counter({(13, 3040, 2, 1): 360, (13, 3040, 2, 0): 240,
                       (13, 6657, 2, 1): 180, (13, 6657, 2, 0): 120,
                       (13, 1, 2, 1): 100})
    pairs = Counter({(13, 3040, 6657, 2, 1): 310, (13, 6657, 3040, 2, 1): 100})
    def check(picks, cells, conditional):
        assert list(conditional) == [(13, 3040, 6657)]
        assert conditional[13, 3040, 6657][11] == 310

    pick = rank_choices((choices, pairs), {13: .55}, check)[13]
    assert pick["share"] == .6 and pick["wr"] == .6
    assert round(pick["lift"], 4) == .05
    assert [x["share"] for x in pick["items"]] == [.6, .3]
    assert not pick["common_only"]
    assert rank_choices((choices, pairs), {13: .65}, check)[13]["common_only"]
