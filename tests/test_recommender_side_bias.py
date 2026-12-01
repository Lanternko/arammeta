"""Displayed win rates must not treat every team as blue side."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recommend_gui as gui  # noqa: E402
from aram_nn.recommend import LRModel, suggest_for_cell  # noqa: E402

INTERCEPT = 0.07


class FakeComposition:
    """Additive stand-in with the same surface CompositionLRModel exposes."""

    intercept = INTERCEPT

    def __init__(self, calibrated: float | None) -> None:
        self.single_team_intercept = calibrated

    def team_logit_contribution(self, team):
        return sum(0.01 * cid for cid in team), []


def _lr() -> LRModel:
    ids = list(range(1, 11))
    coef = np.array([0.01 * cid for cid in ids])
    return LRModel(
        coef=coef, intercept=INTERCEPT,
        champ_to_idx={cid: i for i, cid in enumerate(ids)}, n_champs=len(ids),
        coef_mean=float(coef.mean()), coef_std=float(coef.std()),
    )


MY, ENEMY = [1, 2, 3, 4, 5], [6, 7, 8, 9, 10]


@pytest.mark.parametrize("comp", [FakeComposition(-0.2), None])
def test_matchup_is_antisymmetric_across_sides(comp):
    blue = gui.predict_matchup_prob(MY, ENEMY, _lr(), comp, "blue")
    red = gui.predict_matchup_prob(ENEMY, MY, _lr(), comp, "red")
    assert blue + red == pytest.approx(1.0)


@pytest.mark.parametrize("comp", [FakeComposition(-0.2), None])
def test_mirror_matchup_only_differs_by_side(comp):
    def p(side):
        return gui.predict_matchup_prob(MY, MY, _lr(), comp, side)

    assert p(None) == pytest.approx(0.5)
    assert p("blue") == pytest.approx(gui._sigmoid_scalar(INTERCEPT))
    assert p("red") == pytest.approx(gui._sigmoid_scalar(-INTERCEPT))


def test_suggestions_use_side_neutral_calibration():
    out = suggest_for_cell(MY, 1, [9, 10], _lr(), None, FakeComposition(-0.2))
    keep = next(s for s in out if s.source == "keep")
    assert keep.win_prob == pytest.approx(gui._sigmoid_scalar(0.15 - 0.2))
    assert keep.delta == pytest.approx(0.0)
    assert [s.champion_id for s in out] == [10, 9, 1]
    for s in out:
        assert s.delta == pytest.approx(s.win_prob - keep.win_prob)


def test_suggestions_without_calibration_keep_previous_anchor():
    out = suggest_for_cell(MY, 1, [10], _lr(), None, FakeComposition(None))
    keep = next(s for s in out if s.source == "keep")
    assert keep.win_prob == pytest.approx(gui._sigmoid_scalar(0.15 + INTERCEPT))
