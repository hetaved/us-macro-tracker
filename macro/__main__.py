"""Command line. After a big release: refresh, add the release, write a note."""

import argparse
import re
import sys
from datetime import date
from pathlib import Path

import anthropic
import httpx2 as httpx

from . import checks, read, sources, store, yields
from .guides import GUIDES
from .models import Buyers, Figure, Release, Sheet


def finish(release: Release, page: str | None = None) -> None:
    store.add(release)
    print(f"Saved {release.id}")
    for problem in checks.problems(release, page, store.values_before(release, store.load())):
        print("CHECK:", problem)
    print("Page updated:", store.build())


def make_id(kind: str, period: str, released: date) -> str:
    extra = f"-{period.split('-')[0]}y" if kind == "auction" else ""
    return f"{kind}-{released.isoformat()}{extra}"


def number(text: str) -> float | None:
    text = re.sub(r"[,%\s]", "", text)
    return float(text) if text else None


def cmd_add(args) -> None:
    """Asks for each figure in turn. Needs no AI and no key."""
    url = input("Address of the official page: ").strip()
    sources.check_address(url)
    released = date.fromisoformat(input("Release date, such as 2027-01-13: ").strip())
    period = input("What it covers, such as December 2026 or 10-year note: ").strip()
    before = store.last_before(args.kind, period, released)
    known = {figure.name: figure.value for figure in before.figures} if before else {}
    figures = []
    for name in GUIDES[args.kind]["figures"]:
        value = number(input(f"{name}: "))
        previous = number(input(f"  previous figure (Enter for {known.get(name)}): "))
        figures.append(
            Figure(
                name=name,
                value=value,
                previous=known.get(name) if previous is None else previous,
                remark=None if value is not None else input("  why is it missing? ").strip(),
            )
        )
    buyers = sheet = None
    if args.kind == "auction":
        print("Competitive amounts awarded, in dollars:")
        buyers = Buyers(**{who: number(input(f"  {who}: ")) for who in Buyers.model_fields})
        print("From the same results sheet, to check the figures above:")
        sheet = Sheet(
            interest_rate=number(input("  interest rate, as a decimal: ")),
            price=number(input("  price per $100: ")),
            issued=input("  issue date (YYYY-MM-DD): ").strip(),
            matures=input("  maturity date: ").strip(),
            recognized=number(input("  Total Par Recognized, without SOMA: ")),
            awarded=number(input("  Total Par Awarded, without SOMA: ")),
        )
    note = input("Your one-line note (Enter to skip): ").strip()
    finish(Release(id=make_id(args.kind, period, released), kind=args.kind, period=period, released=released,
                   url=url, figures=figures, buyers=buyers, sheet=sheet, entered="by_hand", note=note))


def cmd_read(args) -> None:
    page = sources.to_text(sources.download(args.url))
    answer = read.read(args.kind, page)
    before = store.last_before(args.kind, answer.period, answer.released)
    known = {figure.name: figure.value for figure in before.figures} if before else {}
    for figure in answer.figures:
        if figure.previous is None:
            figure.previous = known.get(figure.name)
    finish(Release(id=make_id(args.kind, answer.period, answer.released), kind=args.kind,
                   period=answer.period, released=answer.released, url=args.url,
                   figures=answer.figures, buyers=answer.buyers, sheet=answer.sheet, entered="ai_read"), page)


def cmd_refresh(args) -> None:
    if args.file:
        text = Path(args.file).read_text("utf-8-sig")
    else:
        year = args.year or date.today().year
        text = sources.download(yields.SOURCE.format(year=year)).decode("utf-8-sig")
    curves = yields.parse_treasury(text)
    path, curve_path = store.DATA / "yields.csv", store.DATA / "curves.csv"
    saved = yields.load(path) | yields.two_and_ten(curves)
    yields.save(saved, path)
    yields.save_curves(yields.load_curves(curve_path) | curves, curve_path)
    print("Yields saved up to", max(saved))
    if not args.file:
        store.save_rates(sources.download(store.RATES_SOURCE))
    print("Page updated:", store.build())


def cmd_note(args) -> None:
    store.change(args.id, note=args.text)
    print("Page updated:", store.build())


def cmd_checked(args) -> None:
    store.change(args.id, checked=True)
    print("Page updated:", store.build())


def cmd_list(args) -> None:
    for r in store.load():
        print(f"{r.id:18} {'checked' if r.checked else '-':8} {GUIDES[r.kind]['name']}, {r.period}")


def cmd_build(args) -> None:
    if args.refreshed:
        store.mark_refreshed()
    print("Page updated:", store.build())


def main() -> None:
    parser = argparse.ArgumentParser(prog="macro", description=__doc__)
    commands = parser.add_subparsers(required=True)

    def command(name, run, text):
        made = commands.add_parser(name, help=text)
        made.set_defaults(run=run)
        return made

    command("add", cmd_add, "type in a release").add_argument("kind", choices=GUIDES)
    reader = command("read", cmd_read, "let Claude read a release from its official page")
    reader.add_argument("kind", choices=GUIDES)
    reader.add_argument("url")
    rates = command("refresh", cmd_refresh, "download the latest Treasury yields and overnight rates")
    rates.add_argument("--year", type=int)
    rates.add_argument("--file", help="a Treasury CSV file you already downloaded")
    note = command("note", cmd_note, "write your one-line note on a release")
    note.add_argument("id")
    note.add_argument("text")
    command("checked", cmd_checked, "mark that you compared a release with its source").add_argument("id")
    command("list", cmd_list, "show the ids of saved releases")
    command("build", cmd_build, "rebuild the page").add_argument(
        "--refreshed", action="store_true", help="also save the time now as the last refresh")

    args = parser.parse_args()
    try:
        args.run(args)
    except KeyError as error:
        sys.exit(f"Stopped: there is no release called {error}. Use 'list' to see them.")
    except (sources.SourceError, read.ReadError, ValueError, OSError) as error:
        sys.exit(f"Stopped: {error}")
    except anthropic.AuthenticationError:
        sys.exit("Stopped: the Claude API key is wrong. Use 'add' to type the figures instead.")
    except anthropic.APIError as error:
        sys.exit(f"Stopped: the Claude API returned an error: {error}")
    except httpx.HTTPError as error:
        sys.exit(f"Stopped: could not download the page: {error}")


if __name__ == "__main__":
    main()
