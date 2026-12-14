#!/usr/bin/env python3
"""Fixture for the clamped stipend: a stipend total that never displays negative.

Shape under test (owner request, 2026-09-22):
  - a hidden "spent" point type, startingSum 0, fed only by PLAIN cost scores on
    the section's choices, so its total runs negative by the amount spent;
  - the visible stipend point type, startingSum 600, with one auto-active host
    carrying `@min(600, 0 - {spent})` so the displayed total is 600 - spent,
    floored at 0;
  - Choice Points take the excess through a second auto-active host carrying
    `@max(0, 0 - {spent} - 600)`.

Also checks the label shape with `plussOrMinusAdded: false` on every point type.

Run:  python3 build_stipend3.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_fixtures import choice, point, project, row, score, write  # noqa: E402

CP, STIP, SPENT = "point-cp", "point-stip", "point-spent"


def expr(idx, pt, formula, **extra):
    return score(idx, pt, 0, useExpression=True, expValue=formula,
                 showScore=False, beforeText="", afterText="", **extra)


hosts = row("row-hosts", "(hidden) stipend hosts", [
    choice("choice-hstip", "(internal) stipend clamp",
           [expr("s-hstip", STIP, "@min(600, 0 - {%s})" % SPENT)],
           isAutoActive=True),
    choice("choice-hcp", "(internal) stipend overflow",
           [expr("s-hcp", CP, "@max(0, 0 - {%s} - 600)" % SPENT)],
           isAutoActive=True),
])
spend = row("row-spend", "Section", [
    choice("choice-a", "A (200)", [score("s-a", SPENT, 200, beforeText="",
                                         afterText="EP")]),
    choice("choice-b", "B (500)", [score("s-b", SPENT, 500, beforeText="",
                                         afterText="EP")]),
    choice("choice-c", "C (100 CP)", [score("s-c", CP, 100, beforeText="",
                                            afterText="CP")]),
    choice("choice-d", "D (drawback, gives 100 CP)",
           [score("s-d", CP, -100, beforeText="", afterText="CP")]),
])

p = project(
    [point(CP, "Choice Points", 1000, plussOrMinusAdded=False),
     point(STIP, "EGO Stipend", 600, plussOrMinusAdded=False),
     point(SPENT, "EGO spent", 0, plussOrMinusAdded=False,
           isNotShownPointBar=True, isNotShownObjects=False)],
    [hosts, spend])
write("fixture-stipend3.json", p)

cases = [
 {"name": "nothing-spent-shows-the-full-stipend", "actions": [],
  "expect": {"totals": {STIP: 600, CP: 1000, SPENT: 0}}},
 {"name": "spending-200-leaves-400", "actions": [{"select": "choice-a"}],
  "expect": {"totals": {STIP: 400, CP: 1000, SPENT: -200}}},
 {"name": "spending-700-stops-the-stipend-at-zero-and-charges-cp",
  "actions": [{"select": "choice-a"}, {"select": "choice-b"}],
  "expect": {"totals": {STIP: 0, CP: 900, SPENT: -700}}},
 {"name": "deselect-restores-both",
  "actions": [{"select": "choice-a"}, {"select": "choice-b"},
              {"deselect": "choice-b"}],
  "expect": {"totals": {STIP: 400, CP: 1000}}},
 {"name": "deselect-the-other-one-restores-both",
  "actions": [{"select": "choice-a"}, {"select": "choice-b"},
              {"deselect": "choice-a"}],
  "expect": {"totals": {STIP: 100, CP: 1000}}},
 {"name": "a-cp-choice-is-unaffected",
  "actions": [{"select": "choice-a"}, {"select": "choice-b"},
              {"select": "choice-c"}],
  "expect": {"totals": {STIP: 0, CP: 800}}},
 {"name": "exactly-600-spent-is-zero-and-no-cp",
  "actions": [{"select": "choice-a"}, {"select": "choice-b"},
              {"deselect": "choice-a"}, {"select": "choice-a"}],
  "expect": {"totals": {STIP: 0, CP: 900}}},
 {"name": "cost-label-has-no-minus-sign", "actions": [{"select": "choice-a"}],
  "expect": {"text_has": {"choice-a": ["200 EP"]},
             "text_lacks": {"choice-a": ["-200", "+200"]}}},
 {"name": "gain-label-has-no-plus-sign", "actions": [{"select": "choice-d"}],
  "expect": {"totals": {CP: 1100},
             "text_has": {"choice-d": ["100 CP"]},
             "text_lacks": {"choice-d": ["+100", "-100"]}}},
 {"name": "hidden-spent-pool-is-not-in-the-bar", "actions": [],
  "expect": {"bar_has": ["EGO Stipend"], "bar_lacks": ["EGO spent"]}},
]
(HERE / "cases-stipend3.json").write_text(json.dumps(
    {"_note": "Clamped stipend + sign-free labels. Run from "
              "ICCPlus/tools/icc-harness: uv run python <engine>/run_ms.py "
              "<engine>/fixture-stipend3.json --cases <engine>/cases-stipend3.json",
     "cases": cases}, indent=1))
print("wrote cases-stipend3.json (%d cases)" % len(cases))
