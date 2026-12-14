"""Throwaway fixture: one cap across several rows via selFromGroups, raised by a
second choice ("Twisting Paths"). Two candidate encodings are built side by side.

Run: uv run python build_origincap.py   (writes fixture-origincap.json here)
"""
import build_fixtures as B

P = "point-p1"
GA, GB, GC = "group-a", "group-b", "group-c"
TP = "choice-tp"


def cap_nested(group):
    """Variant A: two selFromGroups caps, each nested-gated on Twisting Paths.

    engine-notes 8: a requirement whose nested `requireds` are unsatisfied is
    SKIPPED, so each cap applies only in its own Twisting Paths state.
    """
    return [
        B.req("selFromGroups", selGroups=[group], selNum=1, selFromOperators="3",
              requireds=[B.req("id", reqId=TP, required=False)]),
        B.req("selFromGroups", selGroups=[group], selNum=2, selFromOperators="3",
              requireds=[B.req("id", reqId=TP)]),
    ]


def cap_or(group):
    """Variant B: (cap 1 OR Twisting Paths) AND cap 2."""
    return [
        B.req("or", orNum=1, orRequireds=[
            B.req("selFromGroups", selGroups=[group], selNum=1,
                  selFromOperators="3"),
            B.req("id", reqId=TP),
        ]),
        B.req("selFromGroups", selGroups=[group], selNum=2, selFromOperators="3"),
    ]


def cap_plain(group):
    """Variant C (control): a flat cap of 1, never raised."""
    return [B.req("selFromGroups", selGroups=[group], selNum=1,
                  selFromOperators="3")]


def members(prefix, group, caps):
    out = []
    for i in (1, 2, 3, 4):
        out.append(B.choice(f"choice-{prefix}{i}", f"{prefix}{i} (10)",
                            [B.score(f"s-{prefix}{i}", P, 10)],
                            requireds=list(caps), groups=[group]))
    return out


rows = [B.row("row-tp", "Twisting Paths", [B.choice(TP, "Twisting Paths")])]
groups = []
for prefix, group, caps in (("a", GA, cap_nested(GA)),
                            ("b", GB, cap_or(GB)),
                            ("c", GC, cap_plain(GC))):
    ms = members(prefix, group, caps)
    # two rows per variant, to prove the cap spans rows
    rows.append(B.row(f"row-{prefix}1", f"{prefix} rowI", ms[:2]))
    rows.append(B.row(f"row-{prefix}2", f"{prefix} rowII", ms[2:]))
    groups.append({"id": group, "name": group, "category": -1,
                   "elements": [m["id"] for m in ms], "rowElements": []})

B.write("fixture-origincap.json",
        B.project([B.point(P, "P1", 1000)], rows, groups=groups))
