"""How much do the results depend on the two settings that were chosen rather than learned?

Validation images only: the score limit of the improved method, and the cell radius of the photo
the baseline was tuned on, which decides how far `rescaled` shrinks an image.
"""

import json
from functools import partial

from cellcount import baseline, improved
from cellcount.dataset import split_ids
from cellcount.evaluate import WORKERS, _run
from cellcount.metrics import score
from cellcount.paths import DATA, RESULTS
from cellcount.types import CountResult

LIMITS = (0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95)
RADII = (15.0, 16.0, 17.0, baseline.TUNED_CELL_RADIUS, 19.0, 20.0, 22.0)


def at_limit(result: CountResult, limit: float) -> CountResult:
    """The same candidates, counted with another score limit."""
    everything = (*result.detections, *result.rejected)
    return CountResult(
        detections=tuple(d for d in everything if d.score >= limit),
        rejected=tuple(d for d in everything if d.score < limit),
    )


def _row(pairs: list) -> dict:
    scores = score(pairs)
    return {
        kind: {"f1": round(s.f1, 3), "count_mae": round(s.count_mae, 2)}
        for kind, s in scores.items()
    }


def write_sweep() -> None:
    methods = {"improved": improved.count_cells} | {
        f"radius {r}": partial(baseline.count_cells, tuned_radius=r) for r in RADII
    }
    runs = _run(split_ids("val"), methods, DATA, WORKERS)
    report = {
        "part": "val",
        "improved_score_limit": {
            str(limit): _row(
                [(at_limit(found["improved"], limit), labels) for found, labels, _ in runs]
            )
            for limit in LIMITS
        },
        "baseline_tuned_radius": {
            str(r): _row([(found[f"radius {r}"], labels) for found, labels, _ in runs])
            for r in RADII
        },
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "val_sweep.json").write_text(json.dumps(report, indent=1) + "\n")
    for name in ("improved_score_limit", "baseline_tuned_radius"):
        print(f"\n**{name}** (validation)\n")
        print("| Value | RBC F1 | RBC count MAE | WBC F1 | WBC count MAE |")
        print("|---|---:|---:|---:|---:|")
        for value, row in report[name].items():
            r, w = row["rbc"], row["wbc"]
            print(f"| {value} | {r['f1']} | {r['count_mae']} | {w['f1']} | {w['count_mae']} |")
