"""Fixture for per-tick PRICES on a multi-select counter, bracketed-total shape.

The shape under test is the one the owner hand-authored in the editor
(choice-gubv / choice-6agw): the counter choice carries only zero-value display
scores with `id: ""`, and a hidden auto-active host carries one score per tier
holding that tier's TOTAL, gated to exactly one tick by a pair of `/ON#k`
requirements ("at least k" AND NOT "at least k+1").

Scenarios, one point type each so they do not interfere:

  A  host in a hidden, self-gated row; counter carries the display scores.
     This is the owner's exact shape.
  B  host in an ordinary visible row (isolates "the hidden row broke it").
  C  counter with no display scores at all (isolates "the id:'' scores broke it").
  D  the counter's own score is the bracket (the shape section 13 says is wrong),
     kept as a control.
  E  split hosts, low (tier-I total) and high (the rest), plus a half discounter
     and a free-100 discounter targeting groups. This is the STEP 1/2 shape.

Run: uv run python build_msprice.py   (writes fixture-msprice.json here)
"""
import build_fixtures as B

TIERS = [0, 100, 200, 400, 600]        # tier k is reached at tick k+1
CAP = len(TIERS)                       # 5 ticks: Free, 100, 200, 400, 600


def on(cid, k, required=True):
    """`/ON#k` requirement: that counter stands at k or more ticks."""
    return B.req("id", reqId=f"{cid}/ON#{k}", required=required)


def bracket(cid, k, last):
    """Requirements that hold at exactly k ticks (k..k for the last tier)."""
    rs = [on(cid, k)]
    if not last:
        rs.append(on(cid, k + 1, required=False))
    return rs


def display_scores(cid, prefix):
    """The owner's price-display scores: no point type, no value, hidden number."""
    labels = ["Free", "Free -> 100", "100 -> 200", "200 -> 400", "400 -> 600"]
    out = [B.score(f"s-{prefix}-d0", "", 0, requireds=[on(cid, 1, required=False)],
                   beforeText="Free", afterText="", hideValue=True)]
    for k in range(1, CAP + 1):
        out.append(B.score(
            f"s-{prefix}-d{k}", "", 0,
            requireds=bracket(cid, k, k == CAP),
            beforeText=labels[k - 1] if k - 1 < len(labels) else "600",
            afterText="", hideValue=True))
    return out


def host_scores(pt, cid, prefix, tiers=None, **extra):
    """One score per tier, each active in exactly its own tick bracket."""
    tiers = TIERS if tiers is None else tiers
    out = []
    for k, total in enumerate(tiers, start=1):
        if total == 0:
            continue
        out.append(B.score(f"s-{prefix}-h{k}", pt, total,
                           requireds=bracket(cid, k, k == CAP),
                           beforeText="", afterText="", **extra))
    return out


def counter(cid, title, scores, **extra):
    return B.choice(cid, title, scores, isSelectableMultiple=True,
                    isMultipleUseVariable=True, multipleUseVariable=0,
                    numMultipleTimesPluss=CAP, numMultipleTimesMinus=0, **extra)


def host(cid, scores, **extra):
    return B.choice(cid, "(internal) price host", scores, isAutoActive=True,
                    isNotResult=True, isNotBuild=True, isNotSearchable=True,
                    **extra)


def hidden_row(rid, title, objects):
    """The self-gating trick: the row requires a choice that lives inside it."""
    gate = B.choice(f"{rid}-gate", "(internal) gate")
    return B.row(rid, title, [gate] + objects,
                 requireds=[B.req("id", reqId=f"{rid}-gate")])


rows = []
pts = []

# --- A: owner's exact shape -------------------------------------------------
PA = "point-a"
pts.append(B.point(PA, "A", 1000))
rows.append(B.row("row-a", "A: counter", [
    counter("choice-a-ms", "A tiers", display_scores("choice-a-ms", "a"))]))
rows.append(hidden_row("row-a-h", "(hidden) A price host",
                       [host("choice-a-host", host_scores(PA, "choice-a-ms", "a"))]))

# --- B: same, host in a visible row -----------------------------------------
PB = "point-b"
pts.append(B.point(PB, "B", 1000))
rows.append(B.row("row-b", "B: counter", [
    counter("choice-b-ms", "B tiers", display_scores("choice-b-ms", "b"))]))
rows.append(B.row("row-b-h", "B price host (visible)",
                  [host("choice-b-host", host_scores(PB, "choice-b-ms", "b"))]))

# --- C: no display scores on the counter ------------------------------------
PC = "point-c"
pts.append(B.point(PC, "C", 1000))
rows.append(B.row("row-c", "C: counter, no display scores",
                  [counter("choice-c-ms", "C tiers", [])]))
rows.append(hidden_row("row-c-h", "(hidden) C price host",
                       [host("choice-c-host", host_scores(PC, "choice-c-ms", "c"))]))

# --- D: brackets on the counter itself (control; section 13 says wrong) ------
PD = "point-d"
pts.append(B.point(PD, "D", 1000))
rows.append(B.row("row-d", "D: brackets on the counter itself", [
    counter("choice-d-ms", "D tiers", host_scores(PD, "choice-d-ms", "d"))]))

def display_scores_pt(cid, prefix, pt):
    labels = ["Free", "Free -> 100", "100 -> 200", "200 -> 400", "400 -> 600"]
    out = [B.score(f"s-{prefix}-d0", pt, 0, requireds=[on(cid, 1, required=False)],
                   beforeText="Free", afterText="", hideValue=True)]
    for k in range(1, CAP + 1):
        out.append(B.score(f"s-{prefix}-d{k}", pt, 0,
                           requireds=bracket(cid, k, k == CAP),
                           beforeText=labels[k - 1], afterText="",
                           hideValue=True))
    return out



# --- E: split hosts + group discounts ---------------------------------------
PE = "point-e"
pts.append(B.point(PE, "E", 2000))
rows.append(B.row("row-e", "E: counter", [
    counter("choice-e-ms", "E tiers",
            display_scores_pt("choice-e-ms", "e", PE))]))
# low host: the tier-I total only (a score of 100 -> belongs to the "<=100" group)
# high host: every total above 100
low = host("choice-e-low",
           host_scores(PE, "choice-e-ms", "elo", tiers=[0, 100]),
           groups=["group-e", "group-e100"])
high = host("choice-e-high",
            host_scores(PE, "choice-e-ms", "ehi", tiers=[0, 0, 200, 400, 600]),
            groups=["group-e"])
rows.append(hidden_row("row-e-h", "(hidden) E price hosts", [low, high]))
# an ordinary choice and a selectable addon, both group members, to check that a
# group-targeting discounter reaches them
addon = {
    "id": "addon-e1", "title": "<p>E addon (100)</p>", "text": "", "template": 1,
    "addonWidth": "col-12", "image": "", "parentId": "choice-e-par",
    "isSelectable": True, "isActive": False, "multipleUseVariable": 0,
    "requireds": [], "groups": ["group-e", "group-e100"],
    "scores": [B.score("s-e-addon", PE, 100)],
}
rows.append(B.row("row-e-t", "E targets", [
    B.choice("choice-e-plain", "E plain (200)", [B.score("s-e-plain", PE, 200)],
             groups=["group-e"]),
    B.choice("choice-e-par", "E addon parent (100)",
             [B.score("s-e-par", PE, 100)], groups=["group-e", "group-e100"],
             addons=[addon]),
]))
# the two discounters the design calls "helpers": auto-active, gated by an `or`
# over the line's discounters, targeting groups (no isDisChoices).
trig = B.row("row-e-trig", "E discounters", [
    B.choice("choice-e-t1", "E trigger 1"),
    B.choice("choice-e-t2", "E trigger 2"),
])
rows.append(trig)
OR = B.req("or", orNum=1, orRequireds=[B.req("id", reqId="choice-e-t1"),
                                       B.req("id", reqId="choice-e-t2")])
rows.append(hidden_row("row-e-help", "(hidden) E discount helpers", [
    B.discounter("choice-e-half", "E half", operator="3", value=0.5,
                 groups_=["group-e"], isAutoActive=True, requireds=[OR]),
    B.discounter("choice-e-free", "E free-100", operator="5", value=0,
                 groups_=["group-e100"], isAutoActive=True, requireds=[OR]),
]))

# --- F: brackets gated on a hidden COUNT point type -------------------------
# The counter feeds `point-fc` one per tick (a score of -1, since values are
# subtracted), and the host's bracket scores are `points` comparisons against
# that total rather than `/ON#k` requirements. This is the shape the Aleph host
# already uses, so it is the fallback if `/ON#` gates do not make an auto-active
# host reflow.
PF = "point-f"
FC = "point-fc"
pts.append(B.point(PF, "F", 1000))
pts.append(B.point(FC, "F count", 0, isNotShownPointBar=True))


def pbracket(k, last):
    rs = [B.req("points", reqId=FC, reqPoints=k, operator="2")]      # >= k
    if not last:
        rs.append(B.req("points", reqId=FC, reqPoints=k + 1, operator="5"))  # < k+1
    return rs


f_host_scores = []
for _k, _total in enumerate(TIERS, start=1):
    if _total == 0:
        continue
    f_host_scores.append(B.score(f"s-f-h{_k}", PF, _total,
                                 requireds=pbracket(_k, _k == CAP),
                                 beforeText="", afterText=""))
rows.append(B.row("row-f", "F: counter feeding a count pool", [
    counter("choice-f-ms", "F tiers",
            [B.score("s-f-count", FC, -1, showScore=False)]
            + display_scores("choice-f-ms", "f"))]))
rows.append(hidden_row("row-f-h", "(hidden) F price host",
                       [host("choice-f-host", f_host_scores)]))

# --- G: display scores that name a REAL point type and carry value 0 --------
PG = "point-g"
pts.append(B.point(PG, "G", 1000))


rows.append(B.row("row-g", "G: counter, display scores on a real pool", [
    counter("choice-g-ms", "G tiers", display_scores_pt("choice-g-ms", "g", PG))]))
rows.append(hidden_row("row-g-h", "(hidden) G price host",
                       [host("choice-g-host", host_scores(PG, "choice-g-ms", "g"))]))

# --- H: id:"" display scores on the counter, count-pool host ----------------
PH = "point-h"
HC = "point-hc"
pts.append(B.point(PH, "H", 1000))
pts.append(B.point(HC, "H count", 0, isNotShownPointBar=True))
h_host_scores = []
for _k, _total in enumerate(TIERS, start=1):
    if _total == 0:
        continue
    _rs = [B.req("points", reqId=HC, reqPoints=_k, operator="2")]
    if _k != CAP:
        _rs.append(B.req("points", reqId=HC, reqPoints=_k + 1, operator="5"))
    h_host_scores.append(B.score(f"s-h-h{_k}", PH, _total, requireds=_rs,
                                 beforeText="", afterText=""))
rows.append(B.row("row-h", "H: id-blank display scores + count pool", [
    counter("choice-h-ms", "H tiers",
            [B.score("s-h-count", HC, -1, showScore=False)]
            + display_scores("choice-h-ms", "h"))]))
rows.append(hidden_row("row-h-h", "(hidden) H price host",
                       [host("choice-h-host", h_host_scores)]))


# --- J: free-100 as a gated REFUND score, no helper choices -----------------
# Each score of 100 or less in a discountable line carries a second, hidden score
# of the same size and the opposite sign, gated on "at least one of this line's
# discounters is selected". The ordinary x0.5 discounter halves both, so the pair
# nets 0 while a discounter is selected and the refund is absent otherwise.
PJ = "point-j"
pts.append(B.point(PJ, "J", 3000))
JGATE = B.req("selFromGroups", selGroups=["group-jd"], selNum=1,
              selFromOperators="1")


def refund(idx, pt, value, extra_reqs=()):
    return B.score(idx, pt, -value, showScore=False,
                   requireds=[B.req("selFromGroups", selGroups=["group-jd"],
                                    selNum=1, selFromOperators="1")]
                   + [__import__("copy").deepcopy(r) for r in extra_reqs])


j_targets = [
    B.choice("choice-j-100", "J 100", [B.score("s-j-100", PJ, 100),
                                       refund("s-j-100r", PJ, 100)],
             groups=["group-j"]),
    B.choice("choice-j-200", "J 200", [B.score("s-j-200", PJ, 200)],
             groups=["group-j"]),
    B.choice("choice-j-50", "J 50", [B.score("s-j-50", PJ, 50),
                                     refund("s-j-50r", PJ, 50)],
             groups=["group-j"]),
    B.choice("choice-j-par", "J addon parent (200)",
             [B.score("s-j-par", PJ, 200)], groups=["group-j"], addons=[{
                 "id": "addon-j1", "title": "<p>J addon (100)</p>", "text": "",
                 "template": 1, "addonWidth": "col-12", "image": "",
                 "parentId": "choice-j-par", "isSelectable": True,
                 "isActive": False, "multipleUseVariable": 0, "requireds": [],
                 "groups": ["group-j"],
                 "scores": [B.score("s-j-addon", PJ, 100),
                            refund("s-j-addonr", PJ, 100)]}]),
]
rows.append(B.row("row-j-t", "J targets", j_targets))
rows.append(B.row("row-j-d", "J discounters", [
    B.discounter("choice-j-o1", "J origin 1", operator="3", value=0.5,
                 groups_=["group-j"], groups=["group-jd"]),
    B.discounter("choice-j-o2", "J origin 2", operator="3", value=0.5,
                 groups_=["group-j"], groups=["group-jd"]),
]))
rows.append(B.row("row-j", "J: counter", [
    counter("choice-j-ms", "J tiers", display_scores_pt("choice-j-ms", "j", PJ))]))
j_low = host("choice-j-low",
             host_scores(PJ, "choice-j-ms", "jlo", tiers=[0, 100])
             + [refund("s-j-lowr", PJ, 100,
                       extra_reqs=bracket("choice-j-ms", 2, False))],
             groups=["group-j"])
j_high = host("choice-j-high",
              host_scores(PJ, "choice-j-ms", "jhi", tiers=[0, 0, 200, 400, 600]),
              groups=["group-j"])
rows.append(hidden_row("row-j-h", "(hidden) J price hosts", [j_low, j_high]))

groups = [
    {"id": "group-e", "name": "E line", "elements":
        ["choice-e-low", "choice-e-high", "choice-e-plain", "choice-e-par",
         "addon-e1"], "rowElements": []},
    {"id": "group-e100", "name": "E line <=100", "elements":
        ["choice-e-low", "choice-e-par", "addon-e1"], "rowElements": []},
    {"id": "group-j", "name": "J line", "elements":
        ["choice-j-100", "choice-j-200", "choice-j-50", "choice-j-par",
         "addon-j1", "choice-j-low", "choice-j-high"], "rowElements": []},
    {"id": "group-jd", "name": "J discounters", "elements":
        ["choice-j-o1", "choice-j-o2"], "rowElements": []},
]

B.write("fixture-msprice.json", B.project(pts, rows, groups))
