"""Daily Treasury yields, and how much they moved on a given day."""

import csv
import io
from datetime import date, datetime
from pathlib import Path

SOURCE = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
)
MATURITIES = ("1 Mo", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr")
Yields = dict[date, tuple[float, float]]  # day -> (2-year, 10-year)
Curves = dict[date, list[float]]  # day -> one yield for each of MATURITIES


def parse_treasury(text: str) -> Curves:
    found = {}
    for row in csv.DictReader(io.StringIO(text), skipinitialspace=True):
        if all(row.get(name) for name in MATURITIES):
            pattern = "%m/%d/%Y" if len(row["Date"].split("/")[-1]) == 4 else "%m/%d/%y"
            day = datetime.strptime(row["Date"], pattern).date()
            found[day] = [float(row[name]) for name in MATURITIES]
    if not found:
        raise ValueError("No Treasury yields found in this file")
    return found


def two_and_ten(curves: Curves) -> Yields:
    two, ten = MATURITIES.index("2 Yr"), MATURITIES.index("10 Yr")
    return {day: (curve[two], curve[ten]) for day, curve in curves.items()}


def load_curves(path: Path) -> Curves:
    with path.open(newline="", encoding="utf-8") as file:
        return {
            date.fromisoformat(row["date"]): [float(row[name]) for name in MATURITIES]
            for row in csv.DictReader(file)
        }


def save_curves(curves: Curves, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["date", *MATURITIES])
        writer.writerows([day, *curves[day]] for day in sorted(curves))


def load(path: Path) -> Yields:
    with path.open(newline="", encoding="utf-8") as file:
        return {
            date.fromisoformat(row["date"]): (float(row["two_year"]), float(row["ten_year"]))
            for row in csv.DictReader(file)
        }


def save(yields: Yields, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["date", "two_year", "ten_year"])
        writer.writerows([day, *yields[day]] for day in sorted(yields))


def move(yields: Yields, day: date) -> dict | None:
    """Change since the previous trading day, in basis points (hundredths of 1%)."""
    earlier = [other for other in yields if other < day]
    if day not in yields or not earlier:
        return None
    before = max(earlier)
    two, ten = (round((now - then) * 100) for now, then in zip(yields[day], yields[before]))
    return {"since": before.isoformat(), "two_year": two, "ten_year": ten}
