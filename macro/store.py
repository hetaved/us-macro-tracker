"""Saves releases and builds the web page."""

import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import yields
from .guides import GUIDES
from .models import Release

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TEMPLATE = ROOT / "site" / "template.html"
PAGE = ROOT / "docs" / "index.html"
README = ROOT / "README.md"


RATES_SOURCE = "https://markets.newyorkfed.org/api/rates/all/latest.json"


def save_rates(content: bytes) -> None:
    """Updates the daily rates. Those the Fed sets at meetings are edited by hand in rates.json."""
    latest = {row["type"]: row for row in json.loads(content)["refRates"]}
    path = DATA / "rates.json"
    rates = json.loads(path.read_text("utf-8"))
    for rate in rates["now"]:
        if rate.get("daily") in latest:
            row = latest[rate["daily"]]
            rate["value"], rate["as_of"] = f"{row['percentRate']:.2f}%", row["effectiveDate"]
    path.write_text(json.dumps(rates, indent=1, ensure_ascii=False) + "\n", "utf-8")


def load() -> list[Release]:
    return [Release.model_validate(row) for row in json.loads((DATA / "releases.json").read_text("utf-8"))]


def save(releases: list[Release]) -> None:
    rows = sorted(releases, key=lambda r: (r.released, r.id), reverse=True)
    text = json.dumps([r.model_dump(mode="json") for r in rows], indent=1, ensure_ascii=False)
    (DATA / "releases.json").write_text(text + "\n", "utf-8")


def add(release: Release) -> None:
    """Adding the same release again replaces it, but keeps your note."""
    others = load()
    for old in others:
        if old.id == release.id and not release.note:
            release = release.model_copy(update={"note": old.note})
    save([r for r in others if r.id != release.id] + [release])


def last_before(kind: str, period: str, day) -> Release | None:
    """The one to compare with. An auction is compared with the last sale of the same security."""
    for r in load():
        if r.kind == kind and r.released < day and (kind != "auction" or r.period == period):
            return r
    return None


def values_before(release: Release, releases: list[Release]) -> dict[str, float]:
    """The last published figure under each name, skipping any that weren't published."""
    found = {}
    for r in sorted(releases, key=lambda r: r.released, reverse=True):
        if r.kind == release.kind and r.released < release.released and (
            r.kind != "auction" or r.period == release.period
        ):
            for figure in r.figures:
                if figure.value is not None:
                    found.setdefault(figure.name, figure.value)
    return found


def change(release_id: str, **fields) -> None:
    releases = load()
    if release_id not in [r.id for r in releases]:
        raise KeyError(release_id)
    save([r.model_copy(update=fields) if r.id == release_id else r for r in releases])


def mark_refreshed() -> None:
    """Saves the time of a full refresh, for the page and the README. Use it only after checking the official sources."""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    text = f"{now.day} {now:%b %Y}, {now:%H:%M} IST"
    (DATA / "refreshed.txt").write_text(text + "\n", "utf-8")
    readme = README.read_text("utf-8")
    README.write_text(re.sub(r"(?m)^(\*\*Last refreshed:\*\*).*$", rf"\1 {text}", readme), "utf-8")


def build() -> Path:
    daily = yields.load(DATA / "yields.csv")
    curves = yields.load_curves(DATA / "curves.csv")
    data = {
        "guides": GUIDES,
        "yields": [[day.isoformat(), *daily[day]] for day in sorted(daily)],
        "maturities": yields.MATURITIES,
        "curves": [[day.isoformat(), curves[day]] for day in sorted(curves)],
        "rates": json.loads((DATA / "rates.json").read_text("utf-8")),
        "projections": json.loads((DATA / "projections.json").read_text("utf-8")),
        "statements": json.loads((DATA / "statements.json").read_text("utf-8")),
        "bills": json.loads((DATA / "bills.json").read_text("utf-8")),
        "coming": json.loads((DATA / "coming.json").read_text("utf-8")),
        "releases": [r.model_dump(mode="json", exclude={"sheet"}) | {"move": yields.move(daily, r.released)} for r in load()],
    }
    # "<" is escaped so that saved text can never become part of the page's code.
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    PAGE.parent.mkdir(exist_ok=True)
    refreshed = (DATA / "refreshed.txt").read_text("utf-8").strip()
    page = TEMPLATE.read_text("utf-8").replace("__REFRESHED__", refreshed)
    PAGE.write_text(page.replace("__DATA__", text), "utf-8")
    return PAGE
