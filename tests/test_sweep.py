from cellcount.sweep import at_limit
from cellcount.types import CountResult, Detection


def cell(score: float) -> Detection:
    return Detection(kind="rbc", box=(0, 0, 10, 10), score=score)


def test_at_limit_draws_the_line_again_across_kept_and_dropped_candidates():
    result = CountResult(detections=(cell(0.95), cell(0.82)), rejected=(cell(0.6), cell(0.3)))

    assert [d.score for d in at_limit(result, 0.9).detections] == [0.95]
    assert [d.score for d in at_limit(result, 0.5).detections] == [0.95, 0.82, 0.6]
