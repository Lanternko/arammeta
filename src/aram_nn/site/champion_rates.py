"""Champion rate precision shared by public data, ranking views and share cards."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def snapshot_record(record: dict) -> dict:
    """Project an engine row onto tier-list.json precision without mutating it."""
    return {
        **record,
        "bayes_wr": round(float(record.get("bayes_wr") or 0.0), 4),
        "raw_wr": round(float(record.get("raw_wr") or 0.0), 4),
        "prev_mix": round(float(record.get("prev_mix") or 0.0), 3),
    }


def champion_rank_key(row: dict) -> tuple[float, int]:
    """Use the same numeric id tiebreak as the interactive champion overview."""
    return -row["bayes_wr"], int(row["champion_id"])


def browser_percent(value: float) -> str:
    """Match JavaScript (value * 100).toFixed(1), including exact halfway cases."""
    scaled = Decimal.from_float(float(value) * 100)
    return str(scaled.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + "%"
