"""These run without a network connection or an API key."""

import json
import shutil
import sys
from datetime import date
from types import SimpleNamespace

import pytest

from evals import guardrail, reading
from macro import __main__ as cli
from macro import checks, read, sources, store, yields
from macro.guides import GUIDES
from macro.models import Buyers, Figure, Release


def release(value=2.9, quote="The index rose 2.9 percent over the year.", **changes):
    base = dict(id="cpi-2026-12-10", kind="cpi", period="November 2026", released="2026-12-10",
                url="https://www.bls.gov/x", entered="ai_read", figures=[Figure(name="a", value=value, quote=quote)])
    return Release.model_validate(base | changes)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A copy of the data, so that tests never change the real files."""
    shutil.copytree(store.DATA, tmp_path / "data")
    monkeypatch.setattr(store, "DATA", tmp_path / "data")
    monkeypatch.setattr(store, "PAGE", tmp_path / "docs" / "index.html")
    monkeypatch.setattr(store, "README", tmp_path / "README.md")
    return tmp_path


def run(monkeypatch, *args, answers=()):
    queue = list(answers)
    monkeypatch.setattr("builtins.input", lambda prompt: queue.pop(0))
    monkeypatch.setattr(sys, "argv", ["macro", *args])
    cli.main()
    assert not queue


@pytest.mark.parametrize("value, quote", [
    (2.9, "The index rose 2.9 percent over the year."),
    (-0.1, "The index decreased 0.1 percent in November after rising 0.4 percent in October"),
    (4.25, "raise the target range to 4 to 4-1/4 percent"),
    (4.0, "maintain the target range at 3-3/4 to 4 percent"),
    (3.75, "maintain the target range at 3-1/2 to 3-3/4 percent"),
])
def test_figures_that_match_their_sentence_pass(value, quote):
    assert checks.problems(release(value, quote)) == []


@pytest.mark.parametrize("value, quote", [
    (2.8, "The index rose 2.9 percent over the year."),
    (0.1, "The index decreased 0.1 percent in November"),
    (4.0, "maintain the target range at 3-1/2 to 3-3/4 percent"),
    (2.9, None),
    (None, None),
])
def test_figures_that_do_not_match_are_flagged(value, quote):
    assert len(checks.problems(release(value, quote))) == 1


def test_sentence_must_be_on_the_downloaded_page():
    assert checks.problems(release(), "Intro. The index rose 2.9  percent over the year. More.") == []
    assert checks.problems(release(), "The index rose 3.9 percent over the year.")


@pytest.mark.parametrize("buyers, count", [((10, 20, 69, 99), 0), ((10, 20, 60, 99), 1), ((1, 2, 6, 9), 1)])
def test_auction_buyers_must_add_up(buyers, count):
    names = ("dealers", "direct", "indirect", "total")
    made = release(kind="auction", buyers=Buyers(**{n: b * 1e9 for n, b in zip(names, buyers)}),
                   figures=[Figure(name="Offering Amount, $ billion", value=100)])
    assert sum(p.startswith("Buyers") for p in checks.problems(made)) == count


def test_auction_figures_are_recalculated():
    auctions = [r for r in store.load() if r.kind == "auction"]
    assert all(checks.auction_problems(r) == [] for r in auctions)
    for r in auctions:
        for i, step in enumerate((0.001, 0.01, 0.1)):
            wrong = r.model_copy(deep=True)
            wrong.figures[i].value = round(wrong.figures[i].value + step, 3)
            assert len(checks.auction_problems(wrong)) == 1, (r.id, i)
    assert len(checks.auction_problems(auctions[0].model_copy(update={"sheet": None}))) == 1


def test_move_uses_the_previous_trading_day():
    daily = {date(2026, 11, 9): (4.56, 4.88), date(2026, 11, 10): (4.73, 4.98), date(2026, 11, 12): (4.86, 5.10)}
    assert yields.move(daily, date(2026, 11, 12)) == {"since": "2026-11-10", "two_year": 13, "ten_year": 12}
    assert yields.move(daily, date(2026, 11, 11)) is None
    assert yields.move(daily, date(2026, 11, 9)) is None


ROW = "4.35,4.46,4.66,4.77,4.85,4.85,4.86,4.93,5.04,5.46,5.43"
TREASURY = "Date, " + ", ".join(yields.MATURITIES) + "\n"


def test_treasury_file_is_read():
    text = f"{TREASURY}12/24/2026,{ROW}\n12/23/26,{ROW}\n12/22/2026{',' * 11}\n"
    curves = yields.parse_treasury(text)
    assert set(curves) == {date(2026, 12, 24), date(2026, 12, 23)}
    assert yields.two_and_ten(curves)[date(2026, 12, 24)] == (4.85, 5.04)


def test_saved_curves_agree_with_the_daily_yields():
    daily = yields.load(store.DATA / "yields.csv")
    assert yields.two_and_ten(yields.load_curves(store.DATA / "curves.csv")) == daily


@pytest.mark.parametrize("url", ["http://www.bls.gov/a", "https://bls.gov.example.com/a", "https://notbls.gov/a"])
def test_only_official_sites_are_accepted(url):
    with pytest.raises(sources.SourceError):
        sources.check_address(url)


def test_redirect_to_another_site_is_refused(monkeypatch):
    reply = SimpleNamespace(is_redirect=True, headers={"location": "https://example.com/x"})
    monkeypatch.setattr(sources.httpx, "get", lambda *a, **k: reply)
    with pytest.raises(sources.SourceError):
        sources.download("https://www.bls.gov/x")


def test_adding_by_hand_finds_the_previous_figures(workspace, monkeypatch):
    run(monkeypatch, "add", "cpi", answers=[
        "https://www.bls.gov/news.release/cpi.htm", "2027-01-13", "December 2026",
        "3.5%", "", "2.8", "3.0", "", "", "Not given", "Cooler than last month"])
    new = store.load()[0]
    assert [(f.value, f.previous) for f in new.figures] == [(3.5, 3.7), (2.8, 3.0), (None, -0.1)]
    assert (new.id, new.entered, new.note) == ("cpi-2027-01-13", "by_hand", "Cooler than last month")
    assert "Cooler than last month" in store.PAGE.read_text("utf-8")


def test_auction_is_compared_with_the_same_security(workspace, monkeypatch):
    run(monkeypatch, "add", "auction", answers=[
        "https://home.treasury.gov/x", "2026-12-29", "7-year note", "4.9", "", "2.5", "", "44", "",
        "4,000,000,000", "14,000,000,000", "25,000,000,000", "43,000,000,000",
        "4.875", "99.853356", "2026-12-31", "2033-12-31", "110,000,000,000", "44,000,000,000", ""])
    new = store.load()[0]
    assert new.id == "auction-2026-12-29-7y"
    assert [f.previous for f in new.figures] == [4.708, 2.43, 44]
    assert checks.problems(new) == []


def test_reading_a_page_with_ai(workspace, monkeypatch, capsys):
    names = GUIDES["pce"]["figures"]
    page = "<p>The index rose 3.6 percent.</p>" + "<p>filler text</p>" * 60
    answer = read.Answer(period="December 2026", released="2027-01-28", buyers=None, figures=[
        Figure(name=names[0], value=3.6, quote="The index rose 3.6 percent."),
        Figure(name=names[1], value=3.2, quote="Made up: without food and energy it rose 3.2")])
    parse = lambda **request: SimpleNamespace(stop_reason="end_turn", parsed_output=answer)
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(read.anthropic, "Anthropic", lambda: client)
    monkeypatch.setattr(sources, "download", lambda url: page.encode())
    run(monkeypatch, "read", "pce", "https://www.bea.gov/x")
    assert [f.previous for f in store.load()[0].figures] == [3.8, 3.4]
    assert capsys.readouterr().out.count("CHECK:") == 1


@pytest.mark.parametrize("reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_unfinished_ai_answers_are_not_used(reason):
    parse = lambda **request: SimpleNamespace(stop_reason=reason, parsed_output=None)
    with pytest.raises(read.ReadError):
        read.read("cpi", "page", SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse))))


def test_refresh_adds_yields_and_daily_rates(workspace, monkeypatch):
    files = {
        yields.SOURCE.format(year=2026): f"{TREASURY}12/28/2026,{ROW}\n".encode(),
        store.RATES_SOURCE: json.dumps({"refRates": [
            {"type": "SOFR", "effectiveDate": "2026-12-28", "percentRate": 4.3},
            {"type": "SOFRAI", "effectiveDate": "2026-12-28"}]}).encode(),
    }
    monkeypatch.setattr(sources, "download", files.__getitem__)
    run(monkeypatch, "refresh", "--year", "2026")
    saved = yields.load(store.DATA / "yields.csv")
    assert saved[date(2026, 12, 28)] == (4.85, 5.04) and date(2026, 9, 1) in saved
    assert len(yields.load_curves(store.DATA / "curves.csv")[date(2026, 12, 28)]) == 11
    rates = {r["name"]: r["value"] for r in json.loads((store.DATA / "rates.json").read_text("utf-8"))["now"]}
    assert rates["Secured Overnight Financing Rate (SOFR)"] == "4.30%" and rates["Effective Federal Funds Rate (EFFR)"] == "4.14%"


def test_note_is_kept_when_a_release_is_added_again(workspace, monkeypatch):
    run(monkeypatch, "note", "cpi-2026-12-10", "Look again in January")
    run(monkeypatch, "checked", "cpi-2026-12-10")
    store.add(release())
    [kept] = [r for r in store.load() if r.id == "cpi-2026-12-10"]
    assert kept.note == "Look again in January" and not kept.checked  # New figures need a new check.


def test_unknown_id_is_explained(workspace, monkeypatch):
    with pytest.raises(SystemExit, match="no release called"):
        run(monkeypatch, "note", "nope", "x")


def test_saved_text_cannot_break_the_page(workspace, monkeypatch):
    store.build()
    before = store.PAGE.read_text("utf-8").count("</script>")
    run(monkeypatch, "note", "cpi-2026-12-10", "</script><script>alert(1)</script>")
    assert store.PAGE.read_text("utf-8").count("</script>") == before


def test_saved_releases_pass_the_checks():
    daily = yields.load(store.DATA / "yields.csv")
    releases = store.load()
    assert len({r.id for r in releases}) == len(releases) > 0
    for r in releases:
        for address in [r.url, *r.documents.values()]:
            sources.check_address(address)
        assert checks.problems(r, before=store.values_before(r, releases)) == []
        assert [f.name for f in r.figures] == GUIDES[r.kind]["figures"]
        assert yields.move(daily, r.released), f"No yields for {r.id}"


def test_wrong_before_figure_is_flagged():
    releases = store.load()
    new = next(r for r in releases if r.id == "cpi-2026-12-10").model_copy(deep=True)
    # October's 12-month figure was never published, so September's is the one to compare with.
    assert store.values_before(new, releases)[new.figures[0].name] == 3.7
    new.figures[1].previous = 2.7
    assert len(checks.problems(new, before=store.values_before(new, releases))) == 1


def test_checks_still_catch_planted_mistakes():
    result = guardrail.run(store.load())
    caught = result["caught"]
    assert result["false_alarms"][0] == 0
    for mistake in ("Rise and fall mixed up", "Two figures swapped, with their sentences", "Wrong auction buyer amount"):
        assert caught[mistake][0] == caught[mistake][1] > 0


def test_reading_score_counts_wrong_and_missing_figures():
    key = [release(id="a", checked=True, figures=[Figure(name="x", value=2.9), Figure(name="y", value=None)]),
           release(id="b", figures=[Figure(name="x", value=3.0)])]
    result = reading.score([{"id": "a", "figures": [2.9, 1.0], "buyers": None},
                            {"id": "b", "figures": [3.0], "buyers": None}], key)
    assert result["entries"] == [1, 2] and result["figures"] == [2, 3] and result["hand_checked"] == [0, 1]
    assert result["wrong"] == ["a, y: key says None, AI read 1.0"]


def test_page_uses_official_words_and_no_interpretation():
    for guide in GUIDES.values():
        assert "“" in guide["what"] and "why" not in guide
        assert guide["source"][1].startswith("https://")
    page = store.TEMPLATE.read_text("utf-8")
    assert "interpretation" not in page and "investors" not in page
    assert "has no liability for your use" in page  # The New York Fed asks for this notice.
    for r in store.load():
        for detail in r.details:
            assert detail.count("“") == detail.count("”") and "summary" not in detail
    for rate in json.loads((store.DATA / "rates.json").read_text("utf-8"))["now"][1:]:
        assert rate["plain"].startswith("“") and rate["source"][1].startswith("https://")


def test_bill_results_are_consistent():
    for bill in json.loads((store.DATA / "bills.json").read_text("utf-8")):
        sources.check_address(bill["url"])
        b = bill["buyers"]
        assert b["dealers"] + b["direct"] + b["indirect"] == b["total"] <= bill["offering"] * 1e9
        weeks = int(bill["term"].split("-")[0])
        if weeks <= 26:  # Treasury's formula for bills of up to half a year.
            rate = bill["high_rate"] / 100
            assert 36500 * rate / (360 - rate * weeks * 7) == pytest.approx(bill["investment_rate"], abs=0.001)


def test_projections_and_statements_are_complete():
    projections = json.loads((store.DATA / "projections.json").read_text("utf-8"))
    for row in projections["rows"]:
        assert len(row["now"]) == len(row["before"]) == len(projections["years"])
    statements = json.loads((store.DATA / "statements.json").read_text("utf-8"))
    assert set(statements["said"]) == {r.id for r in store.load() if r.kind == "fed"}
    assert all(len(said) == len(statements["topics"]) for said in statements["said"].values())


def test_refresh_time_reaches_the_page_and_the_readme(workspace, monkeypatch):
    store.README.write_text("# Title\n\n**Last refreshed:** old\n\nText\n", "utf-8")
    run(monkeypatch, "build")
    assert store.README.read_text("utf-8").count("old") == 1
    run(monkeypatch, "build", "--refreshed")
    saved = (store.DATA / "refreshed.txt").read_text("utf-8").strip()
    assert saved.endswith("IST") and f"Last refreshed: {saved}" in store.PAGE.read_text("utf-8")
    assert store.README.read_text("utf-8") == f"# Title\n\n**Last refreshed:** {saved}\n\nText\n"
