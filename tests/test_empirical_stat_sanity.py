"""Corrupt end-of-game stats must not reach champion profiles or a shipped model."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import click
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_empirical_champion_scores as emp  # noqa: E402


def _participant(cid: int, team: int, **overrides) -> dict:
    stats = {
        "total_damage_dealt_to_champions": 30000,
        "physical_damage_dealt_to_champions": 5000,
        "magic_damage_dealt_to_champions": 24000,
        "true_damage_dealt_to_champions": 1000,
        "time_ccing_others": 20,
        "total_damage_taken": 25000,
        "damage_self_mitigated": 15000,
        "total_heal": 3000,
        "total_units_healed": 1,
    }
    stats.update(overrides)
    return {"championId": cid, "teamId": team, "stats": stats}


def _game(**bad_stats) -> tuple[int, int, str]:
    players = [_participant(cid, 100 if cid <= 5 else 200) for cid in range(1, 11)]
    players[0]["stats"].update(bad_stats)
    return (1, 1200, json.dumps(players))


def test_clean_games_fold_normally():
    stats = emp.collect_empirical_stats_from_rows([_game(), _game()])
    assert stats[1]["games"] == 2
    assert stats[1]["damage_per_min"] == pytest.approx(1500.0)
    assert stats[1]["magic_damage_ratio"] == pytest.approx(0.8)


@pytest.mark.parametrize("bad", [
    {"magic_damage_dealt_to_champions": -2147480000},        # int32 wrap
    {"total_damage_dealt_to_champions": -5},
    {"true_damage_dealt_to_champions": 3.2e9},               # absurd
    {"total_damage_taken": float("nan")},
    {"total_heal": -1},
])
def test_corrupt_game_is_dropped_whole(bad):
    stats = emp.collect_empirical_stats_from_rows([_game(), _game(**bad)])
    # The corrupt game counts for nobody, teammates and opponents included.
    assert all(row["games"] == 1 for row in stats.values())
    for row in stats.values():
        assert 0.0 <= row["magic_damage_ratio"] <= 1.0
        assert row["damage_per_min"] == pytest.approx(1500.0)


def test_trainer_refuses_poisoned_profiles_and_dead_models():
    pytest.importorskip("sklearn")
    pytest.importorskip("polars")
    import train_composition_lr_pooled as trainer

    good = SimpleNamespace(physical_dpm=300.0, magic_dpm=900.0, true_dpm=50.0)
    bad = SimpleNamespace(physical_dpm=585974.0, magic_dpm=-8089414.3, true_dpm=5169809.1)
    trainer.check_profiles({1: good})
    with pytest.raises(click.ClickException, match=r"\[90\]"):
        trainer.check_profiles({1: good, 90: bad})

    trainer.check_model_alive(SimpleNamespace(coef_=np.array([[0.2, -0.4]])))
    with pytest.raises(click.ClickException, match="dead"):
        trainer.check_model_alive(SimpleNamespace(coef_=np.full((1, 4), 1.5e-13)))
