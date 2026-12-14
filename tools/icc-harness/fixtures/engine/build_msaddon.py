#!/usr/bin/env python3
"""Fixture for a repeatable rider authored as a MULTI-SELECT ADDON.

The shape: a parent choice with one selectable addon that is itself on
multi-select path 1 (`isSelectableMultiple` + `isMultipleUseVariable`). Each tick
applies the addon's scores once more. The price score is hidden and the card
prints a cumulative label instead, from zero-value `hideValue` scores gated on
`<addonId>/ON#k` brackets — so this also checks that an `/ON#` requirement reads
an ADDON's tick count, which the skill listed as unexercised.

Run:  python3 build_msaddon.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_fixtures import choice, point, project, req, row, score, write  # noqa: E402

CP = "point-cp"
PARENT = "choice-parent"
RIDER = "addon-rider"
CAP = 4
COST = 200


def on(k, required=True):
    return req("id", reqId=f"{RIDER}/ON#{k}", required=required)


def bracket(k):
    return [on(k)] + ([on(k + 1, required=False)] if k < CAP else [])


def label(k):
    totals = [COST * i for i in range(1, CAP + 1)]
    if k == 0:
        return f"{totals[0]} CP"
    if k == CAP:
        return f"{totals[k - 1]} CP"
    return f"{totals[k - 1]} CP → {totals[k]} CP"


disp = [score(f"s-d{k}", CP, 0, hideValue=True, beforeText=label(k), afterText="",
              requireds=(bracket(k) if k else [on(1, required=False)]))
        for k in range(0, CAP + 1)]

rider = {
    "id": RIDER, "title": "<p>Extra purchase</p>", "text": "", "template": 1,
    "addonWidth": "col-12", "image": "", "requireds": [], "parentId": PARENT,
    "isSelectable": True, "isActive": False, "hideAddon": True, "showAddon": True,
    "isSelectableMultiple": True, "isMultipleUseVariable": True,
    "multipleUseVariable": 0, "numMultipleTimesPluss": CAP,
    "numMultipleTimesMinus": 0, "initMultipleTimesMinus": 0,
    "scores": disp + [score("s-price", CP, COST, showScore=False, beforeText="",
                            afterText="CP")],
}
parent = choice(PARENT, "Parent (400)",
                [score("s-parent", CP, 400, beforeText="", afterText="CP")])
parent["addons"] = [rider]

p = project([point(CP, "Choice Points", 2000, plussOrMinusAdded=False)],
            [row("row-main", "Main", [parent])])
write("fixture-msaddon.json", p)

A = " → "
cases = [
 {"name": "addon-hidden-until-the-parent-is-selected", "actions": [],
  "expect": {"choices": {RIDER: {"visible": False}}}},
 {"name": "parent-alone-costs-400", "actions": [{"select": PARENT}],
  "expect": {"totals": {CP: 1600}, "choices": {RIDER: {"visible": True}}}},
 {"name": "label-before-any-tick-is-the-first-price",
  "actions": [{"select": PARENT}],
  "expect": {"text_has": {RIDER: ["200 CP"]}, "text_lacks": {RIDER: [A]}}},
 *[{"name": f"tick{k}-charges-{COST * k}",
    "actions": [{"select": PARENT}] + [{"plus": RIDER}] * k,
    "expect": {"totals": {CP: 1600 - COST * k}, "counter": {RIDER: str(k)}}}
   for k in range(1, CAP + 1)],
 {"name": "label-after-one-tick",
  "actions": [{"select": PARENT}, {"plus": RIDER}],
  "expect": {"text_has": {RIDER: ["200 CP" + A + "400 CP"]}}},
 {"name": "label-at-the-cap",
  "actions": [{"select": PARENT}] + [{"plus": RIDER}] * CAP,
  "expect": {"text_has": {RIDER: ["800 CP"]}, "text_lacks": {RIDER: [A]}}},
 {"name": "the-cap-holds",
  "actions": [{"select": PARENT}] + [{"plus": RIDER}] * (CAP + 2),
  "expect": {"totals": {CP: 1600 - COST * CAP}, "counter": {RIDER: str(CAP)}}},
 {"name": "minus-refunds-symmetrically",
  "actions": [{"select": PARENT}] + [{"plus": RIDER}] * 3 + [{"minus": RIDER}] * 3,
  "expect": {"totals": {CP: 1600}, "counter": {RIDER: "0"}}},
 {"name": "deselecting-the-parent-clears-the-rider",
  "actions": [{"select": PARENT}] + [{"plus": RIDER}] * 2
             + [{"deselect": PARENT}],
  "expect": {"totals": {CP: 2000}}},
]
(HERE / "cases-msaddon.json").write_text(json.dumps(
    {"_note": "Multi-select ADDON with bracketed price labels. Run from "
              "ICCPlus/tools/icc-harness: uv run python <engine>/run_ms.py "
              "<engine>/fixture-msaddon.json --cases <engine>/cases-msaddon.json",
     "cases": cases}, indent=1))
print("wrote cases-msaddon.json (%d cases)" % len(cases))
