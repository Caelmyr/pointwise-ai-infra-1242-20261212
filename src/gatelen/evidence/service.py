"""Adjudication of counter events against per-door jitter and recounts.

The question asked of every door is narrow: *is this door's reported event a
real passenger surge, a jitter artefact, or simply unknown?*  Only that door's
own samples, baseline, events and reviews are consulted, which is what keeps D1
and D2 evidence separate.

Status rules
------------
``falsified``
    There is positive evidence the reported spike is a counter artefact: a
    manual recount corroborates the baseline, or the door's own noise centre
    already explains every event (with enough clean samples).
``sustained``
    There is positive evidence of a real surge: a recount corroborates the
    abnormal value, or the door's own noise centre is itself elevated well
    above the baseline.
``unresolved``
    Anything else, in particular a door with too little evidence (for example
    an event that no recount covers and that the noise does not explain).
    Unresolved is never treated as permission to open.

Every statistic is a function of the multiset of readings, and the recount
centre is order-independent, so the report does not depend on upload order.
"""

from gatelen.baseline.service import tolerance_for
from gatelen.evidence.contracts import (
    FALSIFIED,
    SUSTAINED,
    UNRESOLVED,
    EventAssessment,
    EvidenceReport,
)
from gatelen.jitter.service import median, summarize

MIN_SAMPLES = 3


def _review_center(reviews):
    if not reviews:
        return None
    return median([review["value"] for review in reviews])


def assess_door(state, door, baseline):
    """Build the evidence report for a single door."""
    values = state.samples_for(door)
    reviews = state.reviews_for(door)
    noise = summarize(values, baseline)

    center = noise["center"] if noise["center"] is not None else baseline
    tolerance = tolerance_for(baseline)
    recount = _review_center(reviews)
    recount_confirms_baseline = recount is not None and abs(recount - baseline) <= tolerance

    assessments = []
    for event in state.events_for(door):
        delta_baseline = event["value"] - baseline
        delta_noise = event["value"] - center
        assessments.append(
            EventAssessment(
                event_id=event["event_id"],
                value=event["value"],
                delta_baseline=delta_baseline,
                delta_noise=delta_noise,
                explained_by_noise=abs(delta_noise) <= tolerance,
                abnormal=abs(delta_baseline) > tolerance,
                corroborated_by_recount=(
                    recount is not None
                    and abs(event["value"] - recount) <= tolerance
                ),
            )
        )

    status = _status(assessments, center, baseline, tolerance,
                     len(values), recount, recount_confirms_baseline)
    return EvidenceReport(
        door=door,
        status=status,
        baseline=baseline,
        noise_center=center,
        tolerance=tolerance,
        sample_count=len(values),
        events=tuple(assessments),
        noise=noise,
        recount=recount,
        recount_confirms_baseline=recount_confirms_baseline,
    )


def _status(assessments, center, baseline, tolerance, sample_count, recount,
            recount_confirms_baseline):
    if not assessments:
        return UNRESOLVED

    # A recount that lands on the baseline disproves an abnormal spike.
    if recount_confirms_baseline and any(event.abnormal for event in assessments):
        return FALSIFIED

    # A recount that lands on the abnormal value confirms a real surge.
    if recount is not None and all(
            event.corroborated_by_recount for event in assessments):
        return SUSTAINED

    # The door's measured centre is itself clearly elevated above baseline:
    # the events are abnormal *relative to the baseline*, not merely noise.
    if (sample_count >= MIN_SAMPLES
            and center - baseline > tolerance
            and all(event.abnormal for event in assessments)):
        return SUSTAINED

    # The door's own measured jitter explains every event.
    if (sample_count >= MIN_SAMPLES
            and all(event.explained_by_noise for event in assessments)):
        return FALSIFIED

    return UNRESOLVED


def assess_all(state, baseline, doors):
    """Assess every configured door, keyed by door name."""
    return {door: assess_door(state, door, baseline.for_door(door)) for door in doors}
