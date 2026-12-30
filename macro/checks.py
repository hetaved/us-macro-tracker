"""Checks each figure against the official sentence it came from."""

import calendar
import re
import unicodedata
from datetime import date

from .models import Release, Sheet

FRACTIONS = {"1/4": 0.25, "1/2": 0.5, "3/4": 0.75}


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans("“”‘’–−", "\"\"''--"))
    return re.sub(r"\s+", " ", text).strip().lower()


def numbers_in(text: str) -> set[float]:
    """Every number in a sentence. Handles 165,000 and the Fed's style, 3-3/4."""
    text = normalise(text)
    found = {int(whole) + FRACTIONS[part] for whole, part in re.findall(r"(\d+)-(1/4|1/2|3/4)", text)}
    # Take fractions out first, or the 4 in 3-3/4 would count as a 4.
    text = re.sub(r"(?:\d+-)?\d/\d", " ", text)
    return found | {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def says_fall(text: str) -> bool:
    return bool(re.search(r"\b(decreased|declined|fell|dropped)\b|\(-\d", normalise(text)))


def months_before(day: date, months: int) -> date:
    """Securities that mature on the last day of a month also pay interest on last days."""
    last = calendar.monthrange(day.year, day.month)[1]
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    end = calendar.monthrange(year, month + 1)[1]
    return date(year, month + 1, end if day.day == last else min(day.day, end))


def price_from_yield(high_yield: float, sheet: Sheet) -> float:
    """Treasury's formula for notes and bonds that pay interest every six months (31 CFR 356,
    Appendix B), per $100."""
    payments = 1
    while months_before(sheet.matures, 6 * payments) > sheet.issued:
        payments += 1
    first = months_before(sheet.matures, 6 * (payments - 1))
    start = months_before(sheet.matures, 6 * payments)
    left = (first - sheet.issued).days / (first - start).days
    coupon, rate = sheet.interest_rate / 2, high_yield / 200
    at_first = sum(coupon / (1 + rate) ** n for n in range(payments)) + 100 / (1 + rate) ** (payments - 1)
    return at_first / (1 + left * rate) - coupon * (1 - left)


def auction_problems(release: Release) -> list[str]:
    """Recalculates the three auction figures from the rest of the results sheet."""
    sheet = release.sheet
    if sheet is None:
        return ["Auction: the figures from the results sheet are missing, so nothing can be recalculated"]
    found = []
    for figure in release.figures:
        if figure.value is None:
            continue
        if "Yield" in figure.name:
            price = price_from_yield(figure.value, sheet)
            if abs(price - sheet.price) > 0.000002:
                found.append(f"{figure.name}: {figure.value:g} gives a price of {price:.6f}, not {sheet.price:.6f}")
        elif "Ratio" in figure.name:
            ratio = sheet.recognized / sheet.awarded
            if abs(ratio - figure.value) > 0.00501:
                found.append(f"{figure.name}: {figure.value:g}, but the amounts give {ratio:.2f}")
        elif "Offering" in figure.name and abs(sheet.awarded - figure.value * 1e9) > 10e6:
            found.append(f"{figure.name}: {figure.value:g}, but ${sheet.awarded:,.0f} was awarded")
    return found


def problems(release: Release, page: str | None = None, before: dict[str, float] | None = None) -> list[str]:
    """`page` is the text of the official page, when the tool downloaded it itself. `before` holds
    the last saved figure under each name, to compare with the entry's "before" figures."""
    found = []
    for figure in release.figures:
        last = (before or {}).get(figure.name)
        if last is not None and figure.previous != last:
            found.append(f"{figure.name}: 'before' is {figure.previous}, but the last entry says {last:g}")
        if figure.value is None:
            if not figure.remark:
                found.append(f"{figure.name}: no value and no reason given")
            continue
        if not figure.quote:
            # Auction figures come from a table, and are recalculated below.
            if release.entered != "by_hand" and not release.buyers:
                found.append(f"{figure.name}: no sentence from the source")
            continue
        if abs(figure.value) not in numbers_in(figure.quote):
            found.append(f"{figure.name}: {figure.value:g} is not in the quoted sentence")
        elif (figure.value < 0) != says_fall(figure.quote):
            found.append(f"{figure.name}: check whether this was a rise or a fall")
        if release.kind in ("cpi", "pce") and ("food and energy" in normalise(figure.quote)) != (
            "food and energy" in figure.name
        ):
            found.append(f"{figure.name}: the sentence is about a different measure")
        if page is not None and normalise(figure.quote) not in normalise(page):
            found.append(f"{figure.name}: the quoted sentence is not on the page")
    if release.kind == "auction":
        found += auction_problems(release)
    if release.buyers:
        b = release.buyers
        if abs(b.dealers + b.direct + b.indirect - b.total) > 1:
            found.append("Buyers: the three groups do not add up to the total")
        size = next((f.value for f in release.figures if "billion" in f.name), None)
        if size and not 0.8 <= b.total / (size * 1e9) <= 1.0001:
            found.append("Buyers: the total does not fit the offering amount")
    return found
