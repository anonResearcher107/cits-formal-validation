"""Cross-check Tables 1 and 2 and Figure 3 with Python 3.12, without MAL Toolbox."""
from collections import Counter
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def links(name):
    """Check reciprocal fields, counting each directed message exactly once."""
    assets = read(RESULTS / f"{name}.json")["assets"]
    inverse = {"validators": "senders", "senders": "validators",
               "recipients": "issuers", "issuers": "recipients"}
    found = set()
    for key, asset in assets.items():
        for field, peers in asset["associated_assets"].items():
            for peer, label in peers.items():
                target = assets[peer]
                assert label == target["name"]
                assert target["associated_assets"][inverse[field]][key] == asset["name"]
                if field in ("validators", "issuers"):
                    assert asset["type"] == "AA" and target["type"] == "EA"
                    prefix = "q" if field == "validators" else "r"
                    found.add(prefix + asset["name"][1] + label[1])
    return found


def verify_patches():
    profiles = read(HERE / "profiles.json")
    expected = {p: {kind + a[1] + e[1] for kind in "qr" for a, e in assignments.items()}
                for p, assignments in profiles["assignments"].items()}
    for p, target in expected.items():
        assert links(p) == target
    assert expected["P2"] == {"q11", "r11", "q22", "r22"}
    controls = read(HERE / "patches.json")
    reviews = read(RESULTS / "patch-review.json")
    assert len(controls) == len(reviews) == 6
    ready = set()
    failures = set()
    for patch, result in zip(controls, reviews, strict=True):
        name = patch["case"]
        assert name == result["case"]
        base, target = expected[patch["base"]], expected[patch["target"]]
        actual = links(name)
        operations = set()
        unsupported = []
        for op, source, clause in patch["edits"]:
            edge = op[1:]
            assert op[0] in "+-" and edge not in operations
            assert (edge in base) == (op[0] == "-")
            operations.add(edge)
            p = patch["base"] if op[0] == "-" else patch["target"]
            if source != p or edge not in expected[p] or clause != profiles["clauses"][edge[0]]:
                unsupported.append(op)
        assert actual == base ^ operations
        assert sorted(target - actual) == result["missing"]
        assert sorted(actual - target) == result["extra"]
        assert unsupported == result["unsupported"]
        arcs = sorted([[f"E{j}:replyUnavailable", f"A{i}:validationBlocked"]
                       for kind, i, j in actual if kind == "r"])
        assert result["arcs"] == arcs
        graph_ok = all(edge.startswith("q") for edge in actual ^ target)
        assert result["graph_ok"] == graph_ok
        assert result["ready"] == (actual == target and not unsupported and graph_ok)
        if result["ready"]:
            assert operations == (base - target) | (target - base)
            ready.add(name)
        elif graph_ok:
            failures.add(name)
    assert ready == {"onboard", "migrate"}
    assert failures == {"onboard-wrong-source", "migrate-stale-request"}
    print("Table 1: 6 candidates, 4 expected graphs, 2 ready for review.")


def verify_masks():
    labels = ["q11", "q12", "q21", "q22", "r11", "r12", "r21", "r22"]
    totals = Counter()
    with (RESULTS / "enumeration.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 256
    for value, row in enumerate(rows):
        assert int(row.pop("mask")) == value
        assert row.pop("links").split() == [x for i, x in enumerate(labels) if value & (1 << i)]
        q, r = value % 16, value // 16
        expected = dict(built=True, count=value.bit_count() == 4, paired=q == r,
                        one_peer=q == r and q in (5, 6, 9, 10),
                        coverage=(value & 153) == 153, graph=r == 9,
                        count_graph=r == 9 and value.bit_count() == 4,
                        paired_graph=q == r == 9, exact=value == 153, mutant_diff=q != r)
        assert {k: int(v) for k, v in row.items()} == expected, value
        totals.update(expected)
    assert dict(totals) == read(RESULTS / "summary.json")
    assert totals["graph"] - totals["exact"] == 15 and totals["mutant_diff"] == 240
    print("Table 2 and Figure 3: 256 masks, 15 incorrect graph matches, 240 mutation differences.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run Python without -O so assertions are active.")
    verify_patches()
    verify_masks()
