"""Score every method against the labels of one part of the split.

Two things are reported for each method: all images, and only the well-labelled ones, because
a cell that nobody labelled turns a correct detection into a false positive.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from pathlib import Path
from typing import get_args

import cv2
import numpy as np

from cellcount.audit import WELL_LABELLED, label_coverage
from cellcount.dataset import Labels, load_image, load_labels
from cellcount.metrics import score
from cellcount.paths import DATA, RESULTS, SPLIT_FILE
from cellcount.types import CountResult, Kind

Method = Callable[[np.ndarray], CountResult]

WORKERS = 4
ROUNDS = 1000
SEED = 42
PERCENTILES = (2.5, 97.5)
"""The ends of a 95 % interval."""


def default_methods() -> dict[str, Method]:
    from cellcount import baseline, improved

    variants = {
        name: partial(baseline.count_cells, variant=name)
        for name in ("original", "fixed", "rescaled")
    }
    return variants | {"improved": improved.count_cells}


def _run_image(name: str, methods: Mapping[str, Method], root: Path) -> tuple:
    """What every method finds in one image, its labels, and how complete those are."""
    image, labels = load_image(name, root), load_labels(name, root)
    results = {method: count(image.copy()) for method, count in methods.items()}
    return results, labels, label_coverage(image, labels)


def _run(names: Sequence[str], methods: Mapping[str, Method], root: Path, workers: int) -> list:
    one = partial(_run_image, methods=methods, root=root)
    if workers == 1:
        return [one(name) for name in names]
    # One OpenCV thread per process, or the processes fight over the cores.
    with ProcessPoolExecutor(workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        return list(pool.map(one, names))


def _field_totals(
    results: Sequence[tuple[CountResult, Labels]], kind: Kind, fields: Sequence[int]
) -> np.ndarray:
    """One row per field: true positives, counted, labelled, sum of count errors, images."""
    totals = np.zeros((max(fields) + 1, 5))
    for pair, field in zip(results, fields, strict=True):
        one = score([pair])[kind]
        totals[field] += (one.tp, one.counted, one.labelled, one.count_mae, 1)
    return totals


def _resampled(totals: np.ndarray) -> dict[str, np.ndarray]:
    """F1 and count MAE in each bootstrap round. The seed makes the rounds the same for every
    method, so two methods can be compared round by round."""
    fields = len(totals)
    draws = np.random.default_rng(SEED).integers(0, fields, (ROUNDS, fields))
    tp, counted, labelled, error, images = totals[draws].sum(axis=1).T
    cells = counted + labelled
    return {
        "f1": np.divide(2 * tp, cells, out=np.ones_like(tp), where=cells > 0),
        "count_mae": error / images,
    }


def _interval(values: np.ndarray) -> list[float]:
    return [round(float(v), 4) for v in np.percentile(values, PERCENTILES)]


def _score_subset(runs: Sequence[tuple], methods: Sequence[str], fields: Sequence[int]) -> dict:
    report = {"images": len(runs), "fields": len(set(fields))}
    if not runs:
        return report
    _, fields = np.unique(fields, return_inverse=True)

    scores, rounds = {}, {}
    for method in methods:
        results = [(found[method], labels) for found, labels, _ in runs]
        scores[method] = {}
        for kind, values in score(results).items():
            rounds[method, kind] = _resampled(_field_totals(results, kind, fields))
            scores[method][kind] = {key: round(v, 4) for key, v in asdict(values).items()} | {
                f"{metric}_interval": _interval(samples)
                for metric, samples in rounds[method, kind].items()
            }
    report["methods"] = scores

    if {"improved", "rescaled"} <= set(methods):
        report["improved_minus_rescaled"] = {
            kind: {
                metric: {
                    "difference": round(
                        scores["improved"][kind][metric] - scores["rescaled"][kind][metric], 4
                    ),
                    "interval": _interval(
                        rounds["improved", kind][metric] - rounds["rescaled", kind][metric]
                    ),
                }
                for metric in ("f1", "count_mae")
            }
            for kind in get_args(Kind)
        }
    return report


def evaluate(
    names: Sequence[str],
    methods: Mapping[str, Method],
    root: Path = DATA,
    groups: Sequence[Sequence[str]] = (),
    workers: int = WORKERS,
) -> dict:
    """Score the methods on these images.

    The intervals come from resampling fields, not single images: two photos of the same field
    (`groups`) are not independent evidence, and treating them so would narrow the intervals.
    """
    group_of = {name: number for number, group in enumerate(groups) for name in group}
    fields = [group_of.get(name, len(groups) + i) for i, name in enumerate(names)]
    runs = _run(names, methods, root, workers)
    well = [i for i, (_, _, coverage) in enumerate(runs) if coverage >= WELL_LABELLED]
    return {
        "all": _score_subset(runs, list(methods), fields),
        "well_labelled": _score_subset(
            [runs[i] for i in well], list(methods), [fields[i] for i in well]
        ),
    }


def _with_interval(value: float, interval: list[float], digits: int) -> str:
    low, high = interval
    return f"{value:.{digits}f} ({low:.{digits}f} to {high:.{digits}f})"


def _table(subset: dict, kind: Kind) -> list[str]:
    lines = [
        "| Method | Labelled | Counted | Precision | Recall | F1 (95 %) "
        "| Count MAE (95 %) | Count bias |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method, kinds in subset["methods"].items():
        s = kinds[kind]
        lines.append(
            f"| {method} | {s['labelled']} | {s['counted']} | {s['precision']:.3f} "
            f"| {s['recall']:.3f} | {_with_interval(s['f1'], s['f1_interval'], 3)} "
            f"| {_with_interval(s['count_mae'], s['count_mae_interval'], 2)} "
            f"| {s['count_bias']:+.2f} |"
        )
    if "improved_minus_rescaled" in subset:
        f1, mae = (subset["improved_minus_rescaled"][kind][m] for m in ("f1", "count_mae"))
        lines += [
            "",
            "Paired difference, improved minus rescaled: "
            f"F1 {_with_interval(f1['difference'], f1['interval'], 3)}, "
            f"count MAE {_with_interval(mae['difference'], mae['interval'], 2)}.",
        ]
    return lines


def markdown(report: dict) -> str:
    """Tables ready to be pasted into the README."""
    lines = []
    for name, title in (("all", "all images"), ("well_labelled", "well-labelled images only")):
        subset = report[name]
        for kind in get_args(Kind):
            lines += ["", f"**{kind.upper()}, {title}** ({subset['images']} images)", ""]
            lines += _table(subset, kind) if subset["images"] else ["No images."]
    return "\n".join(lines).strip()


def write_evaluation(
    part: str,
    methods: Mapping[str, Method] | None = None,
    root: Path = DATA,
    split_file: Path = SPLIT_FILE,
    out_dir: Path = RESULTS,
    workers: int = WORKERS,
) -> None:
    split = json.loads(split_file.read_text())
    report = evaluate(
        split["parts"][part],
        methods or default_methods(),
        root,
        split["same_field_groups"],
        workers,
    )
    header = {
        "part": part,
        "well_labelled_threshold": WELL_LABELLED,
        "bootstrap": {"rounds": ROUNDS, "seed": SEED, "level": 0.95, "resampled": "fields"},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{part}.json").write_text(json.dumps(header | report, indent=1) + "\n")
    print(markdown(report))
