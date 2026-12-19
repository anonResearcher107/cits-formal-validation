"""Reproduce the two S4 revisions, bounded enumeration and MAL rule mutation."""
import csv
import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
from maltoolbox.language import LanguageGraph
from maltoolbox.model import Model
from maltoolbox.attackgraph import AttackGraph

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "profiles.json").read_text())
PROFILES = DATA["assignments"]
LANG = LanguageGraph.from_mal_spec(str(HERE / "s4.mal"))
OUT = HERE / "results"
# Single-digit indices. qij is Ai -> Ej. rij is Ej -> Ai.
UNIVERSE = ["".join(s) for s in product("qr", "12", "12")]


def required(p):
    return {d + a[1] + e[1] for a, e in PROFILES[p].items() for d in "qr"}


def project(model):
    """Read each association once, from its conceptual source."""
    links = set()
    for asset in model.assets.values():
        for field in ("validators", "recipients"):
            for dst in asset.associated_assets.get(field, set()):
                i, j = asset.name[1], dst.name[1]
                links.add("q"+i+j if field == "validators" else "r"+j+i)
    return links


def generate(lang, p, edges, label=None):
    """Instantiate a fixed roster and collect the actual MAL child arcs."""
    m = Model(label or "candidate", lang)
    roster = set(PROFILES[p]) | set(PROFILES[p].values())
    assets = {x: m.add_asset("AA" if x[0] == "A" else "EA", x)
              for x in sorted(roster)}
    for d, i, j in sorted(edges):
        a, e = assets["A"+i], assets["E"+j]
        if d == "q":
            a.add_associated_assets("validators", {e})
        elif d == "r":
            e.add_associated_assets("recipients", {a})
        else:
            raise ValueError(d)
    g = AttackGraph(lang, m)
    arcs = {(n.full_name, c.full_name) for n in g.nodes.values() for c in n.children}
    if label:
        path = OUT / (label + ".json")
        m.save_to_file(str(path))
        # Toolbox associations are sets. Sort JSON keys for stable diffs.
        path.write_text(json.dumps(json.loads(path.read_text()),
                                   indent=2, sort_keys=True) + "\n")
    assert project(m) == edges and len(g.nodes) == len(roster)
    return project(m), arcs


def expected_arcs(p):
    return {(e+":replyUnavailable", a+":validationBlocked")
            for a, e in PROFILES[p].items()}


def apply_patch(patch):
    base, target = patch["base"], patch["target"]
    if (base, target) not in [("P0", "P1"), ("P1", "P2")]:
        raise ValueError("Invalid revision")
    current = required(base)
    add, drop, unsupported = set(), set(), []
    for op, source, clause in patch["edits"]:
        sign, edge = op[:1], op[1:]
        if (sign not in ("+", "-") or edge not in UNIVERSE or
                edge in add | drop or (edge in current) != (sign == "-")):
            raise ValueError(op)
        ref = target if sign == "+" else base
        if (source != ref or edge not in required(ref) or
                clause != DATA["clauses"][edge[0]]):
            unsupported.append(op)
        (add if sign == "+" else drop).add(edge)
    actual, arcs = generate(LANG, target, (current-drop) | add, patch["case"])
    missing = required(target) - actual
    extra = actual - required(target)
    graph_ok = arcs == expected_arcs(target)
    return dict(case=patch["case"], missing=sorted(missing), extra=sorted(extra),
                unsupported=unsupported, graph_ok=graph_ok, arcs=sorted(arcs),
                ready=not (missing or extra or unsupported) and graph_ok)


def enumerate_models(mutant):
    counts = Counter()
    # Separately transcribed P2 target for a cross-check of the profile mapping.
    target = {"q11", "r11", "q22", "r22"}
    assert required("P2") == target
    with (OUT / "enumeration.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        for mask in range(256):
            subset = {e for k, e in enumerate(UNIVERSE) if mask & (1 << k)}
            links, arcs = generate(LANG, "P2", subset)
            _, other = generate(mutant, "P2", subset)
            q = {s[1:] for s in links if s[0] == "q"}
            r = {s[1:] for s in links if s[0] == "r"}
            paired = q == r
            unique = paired and all(sum(x[0] == i for x in q) == 1 for i in "12")
            same = arcs == expected_arcs("P2")
            exact = links == target
            tests = dict(built=True, count=len(links) == 4, paired=paired,
                         one_peer=unique, coverage=target <= links, graph=same,
                         count_graph=len(links) == 4 and same,
                         paired_graph=paired and same, exact=exact,
                         mutant_diff=arcs != other)
            assert (arcs == other) == paired
            assert exact == (paired and same)
            if mask == 0:
                writer.writerow(["mask", "links", *tests])
            writer.writerow([mask, " ".join(sorted(links)), *map(int, tests.values())])
            counts.update(tests)
    return dict(counts)


def main():
    OUT.mkdir(exist_ok=True)
    for p in PROFILES:
        _, arcs = generate(LANG, p, required(p), p)
        assert arcs == expected_arcs(p)
    patches = json.loads((HERE / "patches.json").read_text())
    rows = [apply_patch(p) for p in patches]
    assert [r["ready"] for r in rows] == [False, True, False, False, False, True]
    assert rows[0]["missing"] == ["r21"] and not rows[0]["graph_ok"]
    assert rows[2]["unsupported"] == ["+r21"] and rows[2]["graph_ok"]
    assert rows[4]["extra"] == ["q21"] and rows[4]["graph_ok"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "mutant.mal"
        path.write_text((HERE / "s4.mal").read_text().replace(
            "recipients.validationBlocked", "senders.validationBlocked"))
        summary = enumerate_models(LanguageGraph.from_mal_spec(str(path)))
    assert list(summary.values()) == [256, 70, 16, 4, 16, 16, 6, 1, 1, 240]
    for name, obj in (("patch-review", rows), ("summary", summary)):
        (OUT / (name + ".json")).write_text(json.dumps(obj, indent=2) + "\n")
    print(summary)
    for r in rows:
        print(r["case"], "READY" if r["ready"] else "RETURN")


if __name__ == "__main__":
    main()
