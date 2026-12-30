"""Do the code checks catch wrong figures?

Takes every saved entry, plants one known mistake at a time, and counts how many the checks in
macro/checks.py notice. It also counts false alarms on the entries as they are. Needs no internet
and no AI: python -m evals guardrail
"""

from collections import defaultdict

from macro import checks, store
from macro.models import Release


def planted(release: Release):
    """Yields (type of mistake, copy of the entry with that one mistake in it)."""

    def copy():
        return release.model_copy(deep=True)

    for i, figure in enumerate(release.figures):
        if figure.value is None:
            continue
        step = 0.001 if "Yield" in figure.name else 0.01 if "Ratio" in figure.name else 1000 if "payroll" in figure.name else 0.1
        if release.kind == "fed":
            step = 0.25
        wrong = copy()
        wrong.figures[i].value = round(figure.value + step, 3)
        yield "Slightly wrong figure", wrong
        if figure.value and (release.kind in ("cpi", "pce", "gdp") or "payroll" in figure.name):
            wrong = copy()
            wrong.figures[i].value = -figure.value
            yield "Rise and fall mixed up", wrong
        if figure.previous is not None and figure.previous != figure.value:
            wrong = copy()
            wrong.figures[i].value = figure.previous
            yield "Last time's figure used", wrong
        if figure.previous is not None:
            wrong = copy()
            wrong.figures[i].previous = round(figure.previous + step, 3)
            yield "Wrong 'before' figure", wrong
    if release.kind in ("cpi", "pce"):
        a, b = release.figures[:2]
        if a.value is not None and b.value is not None and a.value != b.value:
            wrong = copy()
            wrong.figures[0].value, wrong.figures[1].value = b.value, a.value
            yield "Two figures swapped", wrong
            wrong = copy()
            for one, other in ((wrong.figures[0], b), (wrong.figures[1], a)):
                one.value, one.quote = other.value, other.quote
            yield "Two figures swapped, with their sentences", wrong
    if release.buyers:
        for who in ("dealers", "direct", "indirect"):
            wrong = copy()
            setattr(wrong.buyers, who, getattr(wrong.buyers, who) * 1.01)
            yield "Wrong auction buyer amount", wrong


def run(releases: list[Release]) -> dict:
    tally = defaultdict(lambda: [0, 0])
    for release in releases:
        before = store.values_before(release, releases)
        for mistake, wrong in planted(release):
            tally[mistake][1] += 1
            tally[mistake][0] += bool(checks.problems(wrong, before=before))
    false_alarms = sum(bool(checks.problems(release, before=store.values_before(release, releases))) for release in releases)
    return {"caught": {k: tuple(v) for k, v in tally.items()}, "false_alarms": (false_alarms, len(releases))}
