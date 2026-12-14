"""Fixture for the "Free" / "100 CP" label on a discounted free-at-100 line.

Compares the old shape (visible 100 score + hidden -100 refund) with the
proposed shape (a visible 100 score gated on "no discounter selected", plus a
zero-value `hideValue` display score labelled "Free" gated on "at least one
discounter selected"). Both are `isNotDiscountable` in the new shape.

Run: uv run python build_freelabel.py   (writes fixture-freelabel.json here)
"""
import build_fixtures as B

P = "point-p1"
DG = "group-disc"
TG = "group-tgt"


def no_disc():
    # "at most 0 members of the discounter group are selected". engine note:
    # with selNum 0 the "at most" form means count == 0.
    return B.req("selFromGroups", selGroups=[DG], selNum=0,
                 selFromOperators="3", showRequired=False)


def any_disc():
    return B.req("selFromGroups", selGroups=[DG], selNum=1,
                 selFromOperators="1", showRequired=False)


def cost(idx, value):
    return B.score(idx, P, value, beforeText="", afterText="CP")


def new_pair(idx, value):
    """Proposed shape: visible cost when undiscounted, "Free" when discounted."""
    return [
        B.score(idx, P, value, beforeText="", afterText="CP",
                isNotDiscountable=True, requireds=[no_disc()]),
        B.score(idx + "-free", P, 0, beforeText="Free", afterText="",
                hideValue=True, isNotDiscountable=True, requireds=[any_disc()]),
    ]


def old_pair(idx, value):
    """Current shape: visible discountable cost + hidden discountable refund."""
    return [
        B.score(idx, P, value, beforeText="", afterText="CP"),
        B.score(idx + "-refund", P, -value, beforeText="", afterText="CP",
                showScore=False, requireds=[any_disc()]),
    ]


targets = [
    B.choice("choice-new100", "NEW 100", new_pair("s-new100", 100),
             groups=[TG]),
    B.choice("choice-new50", "NEW 50", new_pair("s-new50", 50), groups=[TG]),
    B.choice("choice-old100", "OLD 100", old_pair("s-old100", 100),
             groups=[TG]),
    B.choice("choice-t200", "PLAIN 200", [cost("s-t200", 200)], groups=[TG]),
    # a parent with a selectable addon carrying the new pair
    B.choice("choice-parent", "PARENT 200", [cost("s-parent", 200)],
             groups=[TG],
             addons=[{
                 "id": "addon-a100", "title": "<p>ADDON 100</p>", "text": "",
                 "template": 1, "addonWidth": "col-12", "image": "",
                 "requireds": [], "parentId": "choice-parent",
                 "isSelectable": True, "isActive": False, "hideAddon": False,
                 "showAddon": True, "multipleUseVariable": 0,
                 "scores": new_pair("s-a100", 100), "groups": [TG],
             }]),
]

# an undiscounted control line: not in the target group, not reached at all
outside = [B.choice("choice-out100", "OUTSIDE 100", [cost("s-out100", 100)])]


def disc(cid, title):
    return B.discounter(cid, title, operator="3", value=0.5, groups_=[TG],
                        groups=[DG])


rows = [
    B.row("row-disc", "Discounters", [disc("choice-d1", "D1 half"),
                                      disc("choice-d2", "D2 half")]),
    B.row("row-tgt", "Targets", targets),
    B.row("row-out", "Outside the line", outside),
]
groups = [
    {"id": TG, "name": "Targets", "category": -1,
     "elements": ["choice-new100", "choice-new50", "choice-old100",
                  "choice-t200", "choice-parent", "addon-a100"],
     "rowElements": []},
    {"id": DG, "name": "Discounters", "category": -1,
     "elements": ["choice-d1", "choice-d2"], "rowElements": []},
]
proj = B.project([B.point(P, "P1", 1000, plussOrMinusAdded=False)], rows, groups)
B.write("fixture-freelabel.json", proj)
