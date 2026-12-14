"""Throwaway fixture builder for the "100 -> free" discount rule.

Tests several ways to make a companion discounter (operator "5", value 0) apply
only while its partner 0.5 discounter is selected.

Run: uv run python build_free100.py   (writes fixture-free100.json here)
"""
import build_fixtures as B

P = "point-p1"


def targets(v):
    return B.row(f"row-t{v}", f"Targets {v}", [
        B.choice(f"choice-{v}-100", "T100", [B.score(f"s-{v}-100", P, 100)]),
        B.choice(f"choice-{v}-200", "T200", [B.score(f"s-{v}-200", P, 200)]),
    ])


def half(cid, rows_, **extra):
    return B.discounter(cid, "half", operator="3", value=0.5, rows_=rows_, **extra)


def free(cid, choices, **extra):
    return B.discounter(cid, "free100", operator="5", value=0, choices=choices,
                        **extra)


rows = []
# a never-selected gate choice, to build rows that are never rendered
rows.append(B.row("row-never", "never", [B.choice("choice-never", "never")]))
NEVER = [B.req("id", reqId="choice-never")]

# variant 1: control. auto-active companion, no gate, in a never-rendered row.
rows += [targets(1),
         B.row("row-d1", "D1", [half("choice-d1", ["row-t1"])]),
         B.row("row-h1", "hidden", [free("choice-c1", ["choice-1-100"],
                                         isAutoActive=True)],
               requireds=NEVER)]

# variant 2: auto-active companion gated on the discounter, never-rendered row.
rows += [targets(2),
         B.row("row-d2", "D2", [half("choice-d2", ["row-t2"])]),
         B.row("row-h2", "hidden", [free("choice-c2", ["choice-2-100"],
                                         isAutoActive=True,
                                         requireds=[B.req("id", reqId="choice-d2")])],
               requireds=NEVER)]

# variant 3: discounter force-selects the companion in a never-rendered row.
rows += [targets(3),
         B.row("row-d3", "D3", [half("choice-d3", ["row-t3"],
                                     activateOtherChoice=True,
                                     activateThisChoice="choice-c3")]),
         B.row("row-h3", "hidden", [free("choice-c3", ["choice-3-100"])],
               requireds=NEVER)]

# variant 4: auto-active companion gated on the discounter, in a VISIBLE row.
rows += [targets(4),
         B.row("row-d4", "D4", [half("choice-d4", ["row-t4"])]),
         B.row("row-h4", "visible companion row",
               [free("choice-c4", ["choice-4-100"], isAutoActive=True,
                     requireds=[B.req("id", reqId="choice-d4")])])]

# variant 5: auto-active companion, ungated, in a row gated on the discounter.
rows += [targets(5),
         B.row("row-d5", "D5", [half("choice-d5", ["row-t5"])]),
         B.row("row-h5", "row gated on d5",
               [free("choice-c5", ["choice-5-100"], isAutoActive=True)],
               requireds=[B.req("id", reqId="choice-d5")])]

# variant 6: two discounter pairs on the same target row (non-stacking check),
# using whichever companion mechanism variant 4/5 proves out. Both shapes are
# present; cases pick the ones that work.
rows += [targets(6),
         B.row("row-d6", "D6", [half("choice-d6a", ["row-t6"]),
                                half("choice-d6b", ["row-t6"])]),
         B.row("row-h6", "companions 6",
               [free("choice-c6a", ["choice-6-100"], isAutoActive=True,
                     requireds=[B.req("id", reqId="choice-d6a")]),
                free("choice-c6b", ["choice-6-100"], isAutoActive=True,
                     requireds=[B.req("id", reqId="choice-d6b")])])]

proj = B.project([B.point(P, "P1", 1000)], rows)
B.write("fixture-free100.json", proj)
