"""python -m evals: runs both evals. Add 'guardrail' or 'reading' to run one."""

import argparse
import json

from macro import store

from . import guardrail, reading


def share(pair) -> str:
    right, total = pair
    return f"{right} of {total}" + (f" ({right / total:.0%})" if total else "")


parser = argparse.ArgumentParser(prog="evals", description=__doc__)
parser.add_argument("which", nargs="?", choices=["guardrail", "reading"])
parser.add_argument("--live", action="store_true", help="read the pages again with the paid Claude API")
args = parser.parse_args()
releases = store.load()

if args.which != "reading":
    result = guardrail.run(releases)
    print("GUARDRAIL: planted mistakes that the code checks caught")
    for mistake, pair in result["caught"].items():
        print(f"  {mistake:42}{share(pair)}")
    print(f"  {'All planted mistakes':42}{share([sum(x) for x in zip(*result['caught'].values())])}")
    print(f"  {'False alarms on the real entries':42}{share(result['false_alarms'])}\n")

if args.which != "guardrail":
    if args.live:
        reading.read_live(releases)
    for path in sorted(reading.READINGS.glob("*.json")):
        saved = json.loads(path.read_text("utf-8"))
        result = reading.score(saved["readings"], releases)
        print(f"READING: {path.name}, by {saved['reader']}")
        for name, label in (("entries", "Entries fully right"), ("figures", "Headline figures"),
                            ("buyers", "Auction buyer amounts"), ("hand_checked", "Entries a person has checked")):
            print(f"  {label:42}{share(result[name])}")
        for line in result["wrong"]:
            print("  WRONG", line)
        print()
