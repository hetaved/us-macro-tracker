"""Does the AI copy the right figures from an official page?

Compares saved AI readings with the figures in data/releases.json. That file is the answer key, so
the score means the most for entries a person has compared with the source (python -m macro checked).
    python -m evals reading           score every saved reading in evals/readings/
    python -m evals reading --live    ask Claude to read the pages again first (paid Claude API)
"""

import json
from datetime import date
from pathlib import Path

from macro import read, sources
from macro.models import Buyers, Release

READINGS = Path(__file__).with_name("readings")


def score(readings: list[dict], releases: list[Release]) -> dict:
    """Counts exact matches. An empty figure is right only if the key says it wasn't published."""
    saved = {r.id: r for r in releases}
    result = {"entries": [0, 0], "figures": [0, 0], "buyers": [0, 0], "hand_checked": [0, 0], "wrong": []}
    for reading in readings:
        key, right = saved[reading["id"]], True
        pairs = [("figures", f.name, f.value, v) for f, v in zip(key.figures, reading["figures"], strict=True)]
        if key.buyers:
            pairs += [("buyers", who, getattr(key.buyers, who), reading["buyers"][who]) for who in Buyers.model_fields]
        for group, name, expected, given in pairs:
            result[group][1] += 1
            if expected == given:
                result[group][0] += 1
            else:
                right = False
                result["wrong"].append(f"{key.id}, {name}: key says {expected}, AI read {given}")
        for group in ["entries"] + (["hand_checked"] if key.checked else []):
            result[group][1] += 1
            result[group][0] += right
    return result


def read_live(releases: list[Release]) -> Path:
    made = []
    for r in releases:
        try:
            answer = read.read(r.kind, sources.to_text(sources.download(r.url)))
        except (read.ReadError, sources.SourceError) as error:
            print(f"Left out {r.id}: {error}")
            continue
        made.append({"id": r.id, "figures": [f.value for f in answer.figures],
                     "buyers": answer.buyers.model_dump() if answer.buyers else
                     (dict.fromkeys(Buyers.model_fields) if r.buyers else None)})
    path = READINGS / f"{date.today().isoformat()}-live.json"
    path.write_text(json.dumps({"made": date.today().isoformat(), "reader": read.MODEL,
                                "question": "The instructions in macro/read.py", "readings": made}, indent=1), "utf-8")
    return path
