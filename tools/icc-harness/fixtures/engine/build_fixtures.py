"""Build minimal ICC Plus 2 test projects from ICCPlus/demo-project.json.

Run:  uv run python build_fixtures.py     (or plain python3; stdlib only)
Writes fixture-*.json next to this file.
"""
import copy
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2] / "ICCPlus"
DEMO = json.loads((REPO / "demo-project.json").read_text())

ROW_TMPL = {k: v for k, v in DEMO["rows"][0].items() if k != "objects"}
CHOICE_TMPL = {k: v for k, v in DEMO["rows"][0]["objects"][0].items()}
PT_TMPL = DEMO["pointTypes"][0]


def score(idx, pt, value, **extra):
    s = {"idx": idx, "id": pt, "value": value, "type": "", "requireds": [],
         "beforeText": "Cost:", "afterText": "points", "showScore": True}
    s.update(extra)
    return s


def choice(cid, title, scores=(), **extra):
    c = copy.deepcopy(CHOICE_TMPL)
    c.update({"id": cid, "title": f"<p>{title}</p>", "text": "",
              "scores": list(scores), "requireds": [], "groups": [],
              "addons": [], "objectDesignGroups": []})
    c.update(extra)
    return c


def row(rid, title, objects, **extra):
    r = copy.deepcopy(ROW_TMPL)
    r.update({"id": rid, "title": f"<p>{title}</p>", "titleText": "",
              "requireds": [], "allowedChoices": 0, "currentChoices": 0})
    r.update(extra)
    r["objects"] = objects
    return r


def point(pid, name, start, **extra):
    p = copy.deepcopy(PT_TMPL)
    p.update({"id": pid, "name": name, "beforeText": name + ":",
              "startingSum": start, "initValue": start})
    p.update(extra)
    return p


def req(type_, **extra):
    r = {"required": True, "requireds": [], "orRequired": [], "orRequireds": [],
         "id": "", "type": type_, "reqId": "", "reqId1": "", "reqId2": "",
         "reqId3": "", "reqPoints": 0, "showRequired": False, "operator": "",
         "afterText": "", "beforeText": "Required:", "orNum": 1, "selNum": 1,
         "selFromOperators": "1", "more": [], "selRows": []}
    r.update(extra)
    return r


def project(point_types, rows, groups=(), **extra):
    p = copy.deepcopy(DEMO)
    p["pointTypes"] = point_types
    p["groups"] = list(groups)
    p["rows"] = rows
    p["backpack"] = []
    p["activated"] = [""]
    for i, r in enumerate(rows):
        r["index"] = i
        for j, o in enumerate(r["objects"]):
            o["index"] = j
    p.update(extra)
    return p


def write(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=1))
    print("wrote", name)


def discounter(cid, title, *, operator, value, choices=None, rows_=None,
               groups_=None, point_types=None, stackable=False,
               low_limit=None, **extra):
    """A choice that discounts other choices' scores while it is selected."""
    d = {
        "discountOther": True,
        "discountOperator": operator,
        "discountValue": value,
        "discountShow": True,
        "discountPointTypes": list(point_types or []),
    }
    if groups_ is not None:
        d["discountGroups"] = list(groups_)
    else:
        d["isDisChoices"] = True
        d["discountChoices"] = list(choices or [])
        d["discountRows"] = list(rows_ or [])
    if stackable:
        d["stackableDiscount"] = True
    if low_limit is not None:
        d["discountLowLimitIsOn"] = True
        d["discountLowLimit"] = low_limit
    d.update(extra)
    return choice(cid, title, [], **d)


# ---------------------------------------------------------------- 1. DISCOUNT
def f_discount():
    P = "point-p1"
    P2 = "point-p2"
    targets = row("row-tgt", "Targets", [
        choice("choice-t50", "T50 (100)", [score("s-t50", P, 100)]),
        choice("choice-tfree", "TFree (100)", [score("s-tfree", P, 100)]),
        choice("choice-tflat", "TFlat (100)", [score("s-tflat", P, 100)]),
        choice("choice-tnd", "TNoDiscount (100)",
               [score("s-tnd", P, 100, isNotDiscountable=True)]),
        choice("choice-tst", "TStack (100)", [score("s-tst", P, 100)]),
        choice("choice-tns", "TNonStack (100)", [score("s-tns", P, 100)]),
        choice("choice-tg", "TGroup (100)", [score("s-tg", P, 100)],
               groups=["group-g1"]),
        choice("choice-t2pt", "T2PT (100 p1 + 100 p2)",
               [score("s-t2pta", P, 100), score("s-t2ptb", P2, 100)]),
        choice("choice-tlow", "TLow (100)", [score("s-tlow", P, 100)]),
    ])
    rowwide = row("row-tgt2", "Row-wide targets", [
        choice("choice-r2a", "R2A (100)", [score("s-r2a", P, 100)]),
        choice("choice-r2b", "R2B (100)", [score("s-r2b", P, 100)]),
    ])
    discounters = row("row-disc", "Discounters", [
        discounter("choice-d50", "-50% on T50", operator="3", value=0.5,
                   choices=["choice-t50"]),
        discounter("choice-dfree", "Free TFree", operator="5", value=0,
                   choices=["choice-tfree"]),
        discounter("choice-dflat", "-30 flat on TFlat", operator="1", value=30,
                   choices=["choice-tflat"]),
        discounter("choice-dnd", "Free TNoDiscount", operator="5", value=0,
                   choices=["choice-tnd"]),
        discounter("choice-dst1", "-50% TStack (stackable)", operator="3",
                   value=0.5, choices=["choice-tst"], stackable=True),
        discounter("choice-dst2", "-50% TStack (stackable)", operator="3",
                   value=0.5, choices=["choice-tst"], stackable=True),
        discounter("choice-dns1", "-30 TNonStack", operator="1", value=30,
                   choices=["choice-tns"]),
        discounter("choice-dns2", "-10 TNonStack", operator="1", value=10,
                   choices=["choice-tns"]),
        discounter("choice-dgrp", "-50% group g1", operator="3", value=0.5,
                   groups_=["group-g1"]),
        discounter("choice-dpt", "Free T2PT p2 only", operator="5", value=0,
                   choices=["choice-t2pt"], point_types=[P2]),
        discounter("choice-drow", "-50% whole row-tgt2", operator="3",
                   value=0.5, rows_=["row-tgt2"]),
        discounter("choice-dlow", "Free TLow, floor 60", operator="5", value=0,
                   choices=["choice-tlow"], low_limit=60),
    ])
    groups = [{"id": "group-g1", "name": "G1", "elements": ["choice-tg"],
               "rowElements": []}]
    return project([point(P, "P1", 1000), point(P2, "P2", 1000)],
                   [discounters, targets, rowwide], groups)


# ------------------------------------------------------ 2. NEGATED REQUIREMENT
def f_negreq():
    P = "point-p1"
    return project([point(P, "P1", 1000)], [
        row("row-a", "A", [choice("choice-A", "A (free)")]),
        row("row-b", "B", [
            # choice gated: selectable only while A is NOT selected
            choice("choice-B", "B (needs A unselected)",
                   [score("s-b", P, 10)],
                   requireds=[req("id", reqId="choice-A", required=False)]),
            # score gated: 100 applies only while A is NOT selected
            choice("choice-C", "C (100 unless A)", [
                score("s-c", P, 100,
                      requireds=[req("id", reqId="choice-A", required=False)])]),
            # control: positive id requirement
            choice("choice-D", "D (needs A selected)", [score("s-d", P, 10)],
                   requireds=[req("id", reqId="choice-A", required=True)]),
        ]),
    ])


# ----------------------------------------------------- 3. INSUFFICIENT POINTS
def f_points():
    FREE = "point-free"   # no belowZeroNotAllowed -> may go negative
    HARD = "point-hard"   # belowZeroNotAllowed -> blocks
    return project(
        [point(FREE, "Free", 100), point(HARD, "Hard", 100,
                                         belowZeroNotAllowed=True)],
        [row("row-x", "X", [
            choice("choice-over-free", "costs 150 Free",
                   [score("s-of", FREE, 150)]),
            choice("choice-over-hard", "costs 150 Hard",
                   [score("s-oh", HARD, 150)]),
            choice("choice-ok-hard", "costs 100 Hard",
                   [score("s-kh", HARD, 100)]),
        ])])


# -------------------------------------------- 3b. STIPEND WITH OVERFLOW
def f_stipend():
    MAIN = "point-main"
    STIP = "point-stip"
    section = row("row-section", "Section (stipend)", [
        choice("choice-s200", "S200", [score("s-s200", STIP, 200)]),
        choice("choice-s300", "S300", [score("s-s300", STIP, 300)]),
        choice("choice-s400", "S400", [score("s-s400", STIP, 400)]),
    ])
    main = row("row-main", "Main pool spend", [
        choice("choice-m100", "M100", [score("s-m100", MAIN, 100)]),
    ])
    host = row("row-host", "Overflow host", [
        choice("choice-host", "overflow host", [
            score("s-host", MAIN, 0, useExpression=True,
                  expValue="@max(0, 0 - {point-stip})",
                  beforeText="Overflow:", afterText="")],
               isAutoActive=True)])
    return project(
        [point(MAIN, "Main", 1000),
         point(STIP, "Stipend", 600, isNotShownPointBar=False)],
        [section, main, host])


# --------------------------------------------------- 4. VISIBILITY vs DISABLE
def f_visibility(show_required, req_filter_visible, name):
    P = "point-p1"
    proj = project([point(P, "P1", 1000)], [
        row("row-a", "A", [choice("choice-A", "A")]),
        row("row-b", "B (gated row)", [choice("choice-B", "B")],
            requireds=[req("id", reqId="choice-A",
                           showRequired=show_required)]),
        row("row-c", "C", [
            choice("choice-C", "C (gated choice)",
                   requireds=[req("id", reqId="choice-A",
                                  showRequired=show_required)]),
        ]),
    ])
    proj["styling"] = copy.deepcopy(proj["styling"])
    proj["styling"]["reqFilterVisibleIsOn"] = req_filter_visible
    return name, proj


# ------------------------------------------------------- 5. MULTI-SELECT COST
def f_multi():
    P = "point-p1"
    return project([point(P, "P1", 0)], [
        row("row-m", "Multi", [
            choice("choice-mul", "Drawback +100 per tick, max 3",
                   [score("s-mul", P, -100)],
                   isSelectableMultiple=True, isMultipleUseVariable=True,
                   multipleUseVariable=0,
                   numMultipleTimesPluss=3, numMultipleTimesMinus=0),
        ])])


# ---------------------------------------------- 6. selFromGroups "at most" cap
def f_groupcap():
    P = "point-p1"
    ids = ["choice-g1", "choice-g2", "choice-g3", "choice-g4"]
    # cap requirement: at most K members of group-cap selected
    def mk(cid, k):
        return choice(cid, cid, [score("s-" + cid, P, 1)],
                      groups=["group-cap"],
                      requireds=[req("selFromGroups", selGroups=["group-cap"],
                                     selNum=k, selFromOperators="3")])
    rows = [
        row("row-g1", "G rows 1", [mk(ids[0], 2), mk(ids[1], 2)]),
        row("row-g2", "G rows 2", [mk(ids[2], 2), mk(ids[3], 2)]),
    ]
    groups = [{"id": "group-cap", "name": "Cap", "elements": ids,
               "rowElements": []}]
    return project([point(P, "P1", 100)], rows, groups)


# ------------------------------- 7. row.allowedChoices = 1, and a "Free" score
def f_rowcap():
    P = "point-p1"
    return project([point(P, "P1", 1000)], [
        row("row-one", "Pick one", [
            choice("choice-o1", "O1 (10)", [score("s-o1", P, 10)]),
            choice("choice-o2", "O2 (20)", [score("s-o2", P, 20)]),
        ], allowedChoices=1),
        row("row-free", "Included", [
            choice("choice-free", "Included free",
                   [score("s-free", P, 0, beforeText="", afterText="Free")]),
        ]),
    ])


if __name__ == "__main__":
    write("fixture-discount.json", f_discount())
    write("fixture-negreq.json", f_negreq())
    write("fixture-points.json", f_points())
    write("fixture-stipend.json", f_stipend())
    for sr, rf, nm in [(True, False, "fixture-vis-show.json"),
                       (False, False, "fixture-vis-noshow.json"),
                       (True, True, "fixture-vis-hidden.json")]:
        n, p = f_visibility(sr, rf, nm)
        write(n, p)
    write("fixture-multi.json", f_multi())
    write("fixture-groupcap.json", f_groupcap())
    write("fixture-rowcap.json", f_rowcap())


def f_groupcap_k(k):
    """Same as f_groupcap but with selNum = k, for probing the real cap."""
    P = "point-p1"
    ids = ["choice-g1", "choice-g2", "choice-g3", "choice-g4"]

    def mk(cid):
        return choice(cid, cid, [score("s-" + cid, P, 1)],
                      groups=["group-cap"],
                      requireds=[req("selFromGroups", selGroups=["group-cap"],
                                     selNum=k, selFromOperators="3")])
    rows = [row("row-g1", "G rows 1", [mk(ids[0]), mk(ids[1])]),
            row("row-g2", "G rows 2", [mk(ids[2]), mk(ids[3])])]
    groups = [{"id": "group-cap", "name": "Cap", "elements": ids,
               "rowElements": []}]
    return project([point(P, "P1", 100)], rows, groups)


def f_rowcap_k(k):
    P = "point-p1"
    return project([point(P, "P1", 1000)], [
        row("row-one", "Pick %d" % k, [
            choice("choice-o1", "O1 (10)", [score("s-o1", P, 10)]),
            choice("choice-o2", "O2 (20)", [score("s-o2", P, 20)]),
            choice("choice-o3", "O3 (40)", [score("s-o3", P, 40)]),
        ], allowedChoices=k)])


for _k in (1, 2, 3):
    write("fixture-groupcap-k%d.json" % _k, f_groupcap_k(_k))
write("fixture-rowcap-1.json", f_rowcap_k(1))
write("fixture-rowcap-2.json", f_rowcap_k(2))


def f_freedisplay():
    """How a 'free / already included' choice can be presented."""
    P = "point-p1"
    return project([point(P, "P1", 1000)], [
        row("row-f", "Free display variants", [
            choice("choice-f0", "value 0, default text",
                   [score("s-f0", P, 0)]),
            choice("choice-f1", "value 0, beforeText '', afterText 'Free'",
                   [score("s-f1", P, 0, beforeText="", afterText="Free")]),
            choice("choice-f2", "value 0, showScore false",
                   [score("s-f2", P, 0, showScore=False)]),
            choice("choice-f3", "no scores at all", []),
            choice("choice-f4", "cost 50, showScore false",
                   [score("s-f4", P, 50, showScore=False)]),
        ])])


write("fixture-freedisplay.json", f_freedisplay())
