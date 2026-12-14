"""Throwaway fixture for the Overlord-style stipend: pointType.activatedId
(point bar visible only while a choice is active) and two overspend-to-CP hosts.

Run: uv run python build_stipend2.py   (writes fixture-stipend2.json here)
"""
import build_fixtures as B

MAIN = "point-main"
A = "point-stipA"   # overflow by @max(0, 0 - {pool})
Bp = "point-stipB"  # overflow the Overlord way: gated expression "0 - {pool}"
C = "point-stipC"   # bar gated on an auto-active helper with an `or` requirement

rows = [
    B.row("row-menu", "Menu", [
        B.choice("choice-menuA", "Open A"),
        B.choice("choice-menuB", "Open B"),
        B.choice("choice-menuC1", "Open C1"),
        B.choice("choice-menuC2", "Open C2"),
    ]),
    B.row("row-secA", "Section A", [
        B.choice("choice-a400", "A400", [B.score("s-a400", A, 400)]),
        B.choice("choice-a300", "A300", [B.score("s-a300", A, 300)]),
    ], requireds=[B.req("id", reqId="choice-menuA")]),
    B.row("row-secB", "Section B", [
        B.choice("choice-b400", "B400", [B.score("s-b400", Bp, 400)]),
        B.choice("choice-b300", "B300", [B.score("s-b300", Bp, 300)]),
    ], requireds=[B.req("id", reqId="choice-menuB")]),
    B.row("row-secC", "Section C", [
        B.choice("choice-c400", "C400", [B.score("s-c400", C, 400)]),
        B.choice("choice-c300", "C300", [B.score("s-c300", C, 300)]),
    ], requireds=[B.req("id", reqId="choice-menuC1")]),
    B.row("row-int", "(internal)", [
        B.choice("choice-gate", "(internal) gate"),
        # A: the existing pattern
        B.choice("choice-ovfA", "(internal) overflow A", [
            B.score("s-ovfA", MAIN, 0, useExpression=True,
                    expValue="@max(0, 0 - {%s})" % A, showScore=False)],
            isAutoActive=True),
        # B: the Overlord pattern - plain expression, host gated on "pool <= 0"
        B.choice("choice-ovfB", "(internal) overflow B", [
            B.score("s-ovfB", MAIN, 0, useExpression=True,
                    expValue="0 - {%s}" % Bp, showScore=False)],
            isAutoActive=True,
            requireds=[B.req("points", reqId=Bp, reqPoints=0, operator="4")]),
        # C: overflow plus an auto-active bar gate with an `or` over two menu choices
        B.choice("choice-ovfC", "(internal) overflow C", [
            B.score("s-ovfC", MAIN, 0, useExpression=True,
                    expValue="@max(0, 0 - {%s})" % C, showScore=False)],
            isAutoActive=True),
        B.choice("choice-barC", "(internal) C bar gate", isAutoActive=True,
                 requireds=[B.req("or", orNum=1, orRequireds=[
                     B.req("id", reqId="choice-menuC1"),
                     B.req("id", reqId="choice-menuC2")])]),
    ], requireds=[B.req("id", reqId="choice-gate")]),
]

pts = [
    B.point(MAIN, "Main", 1000),
    B.point(A, "Stipend A", 600, isNotShownPointBar=True,
            activatedId="choice-menuA", isNotShownObjects=True),
    B.point(Bp, "Stipend B", 600, isNotShownPointBar=True,
            activatedId="choice-menuB", isNotShownObjects=True),
    B.point(C, "Stipend C", 600, isNotShownPointBar=True,
            activatedId="choice-barC", isNotShownObjects=True),
]
B.write("fixture-stipend2.json", B.project(pts, rows))
