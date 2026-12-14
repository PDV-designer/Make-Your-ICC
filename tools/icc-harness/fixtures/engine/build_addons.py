"""Throwaway fixture builder for selectable ADDONS (tier chains as addons).

Run: uv run python build_addons.py   (writes fixture-addons.json here)
"""
import build_fixtures as B

P = "point-p1"
P2 = "point-p2"


def addon(aid, parent, title, scores=(), requireds=(), **extra):
    a = {
        "id": aid, "title": f"<p>{title}</p>", "text": "", "template": 1,
        "addonWidth": "col-12", "image": "", "requireds": list(requireds),
        "parentId": parent, "isSelectable": True, "isActive": False,
        "hideAddon": True, "multipleUseVariable": 0, "scores": list(scores),
    }
    a.update(extra)
    return a


rows = []

# --- 1. a tier chain: base choice + two selectable addons, chained requireds
ch_a = B.choice("choice-a", "A base (100)", [B.score("s-a", P, 100)])
ch_a["addons"] = [
    addon("addon-a2", "choice-a", "A tier II (+100)",
          [B.score("s-a2", P, 100)],
          [B.req("id", reqId="choice-a")]),
    addon("addon-a3", "choice-a", "A tier III (+200)",
          [B.score("s-a3", P, 200)],
          [B.req("id", reqId="choice-a"), B.req("id", reqId="addon-a2")]),
]
# --- a 100-cost base whose addon is 200, for the discount arithmetic
ch_b = B.choice("choice-b", "B base (100)", [B.score("s-b", P, 100)])
ch_b["addons"] = [
    addon("addon-b2", "choice-b", "B tier II (+100)",
          [B.score("s-b2", P, 100)],
          [B.req("id", reqId="choice-b")]),
    addon("addon-b3", "choice-b", "B tier III (+200)",
          [B.score("s-b3", P, 200)],
          [B.req("id", reqId="choice-b"), B.req("id", reqId="addon-b2")]),
]
rows.append(B.row("row-t1", "Targets", [ch_a, ch_b]))

# --- 2. an addon that is visible and has no requireds, to test whether it can be
#        selected while its parent is not, and whether its score applies then.
ch_c = B.choice("choice-c", "C base (100)", [B.score("s-c", P, 100)])
ch_c["addons"] = [
    addon("addon-c2", "choice-c", "C free-standing addon (50)",
          [B.score("s-c2", P, 50)], [], hideAddon=False),
]
# --- 3. a non-selectable addon, as a control
ch_d = B.choice("choice-d", "D base (100)", [B.score("s-d", P, 100)])
ch_d["addons"] = [
    addon("addon-d2", "choice-d", "D plain addon (100 score, not selectable)",
          [B.score("s-d2", P, 100)], [], isSelectable=False, hideAddon=False),
]
rows.append(B.row("row-t2", "Targets 2", [ch_c, ch_d]))

# --- 4. discounters
rows.append(B.row("row-d", "Discounters", [
    B.discounter("choice-drow", "half row-t1", operator="3", value=0.5,
                 rows_=["row-t1"]),
    B.discounter("choice-dch", "half addon-b2 by id", operator="3", value=0.5,
                 choices=["addon-b2"]),
    B.discounter("choice-dfree", "free choice-b + addon-b2 by id",
                 operator="5", value=0, choices=["choice-b", "addon-b2"]),
    B.discounter("choice-dfreerow", "free row-t2", operator="5", value=0,
                 rows_=["row-t2"]),
]))

# --- 5. showAddon: keep a tier visible (greyed) while its requirement is unmet
ch_e = B.choice("choice-e", "E base (100)", [B.score("s-e", P, 100)])
ch_e["addons"] = [
    addon("addon-e2", "choice-e", "E tier II (+100)", [B.score("s-e2", P, 100)],
          [B.req("id", reqId="choice-e")], showAddon=True),
    addon("addon-e3", "choice-e", "E tier III (+200)", [B.score("s-e3", P, 200)],
          [B.req("id", reqId="choice-e"), B.req("id", reqId="addon-e2")],
          showAddon=True),
]
# --- 6. isNotDiscountable on an addon score
ch_f = B.choice("choice-f", "F base (100)", [B.score("s-f", P, 100)])
ch_f["addons"] = [
    addon("addon-f2", "choice-f", "F tier II (+100, not discountable)",
          [B.score("s-f2", P, 100, isNotDiscountable=True)],
          [B.req("id", reqId="choice-f")], showAddon=True),
    addon("addon-f3", "choice-f", "F tier III (+200)", [B.score("s-f3", P, 200)],
          [B.req("id", reqId="choice-f"), B.req("id", reqId="addon-f2")],
          showAddon=True),
]
rows.append(B.row("row-t3", "Targets 3", [ch_e, ch_f]))
rows.append(B.row("row-d2", "Discounters 2", [
    B.discounter("choice-dhalf-f", "half f chain by id", operator="3", value=0.5,
                 choices=["choice-f", "addon-f2", "addon-f3"]),
    B.discounter("choice-dfree-f", "free f chain by id", operator="5", value=0,
                 choices=["choice-f", "addon-f2", "addon-f3"]),
]))

B.write("fixture-addons.json", B.project([B.point(P, "P1", 1000)], rows))
