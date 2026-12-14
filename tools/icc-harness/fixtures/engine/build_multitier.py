"""Throwaway fixture for TIER_MODE "multiselect": a tier chain as one counter.

Chain 100/200/400/600 -> per-tick increments 100,100,200,200. A multi-select
choice applies the same scores on every tick, so the per-tick price has to come
from somewhere else. Two candidates:

  "self" - the surcharge scores sit on the choice itself, gated on "<id>/ON#k".
  "host" - the surcharge scores sit on a hidden auto-active host, same gates.

Run: uv run python build_multitier.py   (writes fixture-multitier.json here)
"""
import build_fixtures as B

P = "point-p1"


def gate(cid, k):
    return B.req("id", reqId=f"{cid}/ON#{k}")


def multi(cid, title, cap, scores):
    return B.choice(cid, title, scores, isSelectableMultiple=True,
                    isMultipleUseVariable=True, multipleUseVariable=0,
                    numMultipleTimesPluss=cap, numMultipleTimesMinus=0,
                    initMultipleTimesMinus=0)


# variant "self": surcharges on the choice
m_self = multi("choice-mself", "Self (100/200/400/600)", 4, [
    B.score("s-mself", P, 100),
    B.score("s-mself3", P, 100, requireds=[gate("choice-mself", 3)]),
    B.score("s-mself4", P, 100, requireds=[gate("choice-mself", 4)]),
])
# variant "host": flat score only, surcharges on an auto-active host
m_host = multi("choice-mhost", "Host (100/200/400/600)", 4,
               [B.score("s-mhost", P, 100)])
host = B.choice("choice-h", "(internal) surcharges", [
    B.score("s-h3", P, 100, requireds=[gate("choice-mhost", 3)], showScore=False),
    B.score("s-h4", P, 100, requireds=[gate("choice-mhost", 4)], showScore=False),
], isAutoActive=True)
# variant "mul": multiplyByTimes, for the display question
m_mul = multi("choice-mmul", "MultiplyByTimes (100 x N)", 4,
              [B.score("s-mmul", P, 100, multiplyByTimes=True,
                       displayMulScore=True)])

rows = [
    B.row("row-m", "Multi tiers", [m_self, m_host, m_mul]),
    B.row("row-h", "hidden", [host],
          requireds=[B.req("id", reqId="choice-nogate")]),
    B.row("row-d", "Discounters", [
        B.discounter("choice-dhalf", "half row-m", operator="3", value=0.5,
                     rows_=["row-m"]),
        B.discounter("choice-dhalfhost", "half row-m and the host",
                     operator="3", value=0.5, rows_=["row-m"],
                     choices=["choice-h"]),
    ]),
]
B.write("fixture-multitier.json", B.project([B.point(P, "P1", 1000)], rows))
