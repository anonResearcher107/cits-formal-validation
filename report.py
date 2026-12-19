"""Generate paper tables and the request/reply mask plot without plotting dependencies."""
import csv
import json
from xml.etree import ElementTree as ET


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def draw(rows, destination):
    """Render Figure 3 from the measured flags for each mask."""
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", role="img",
                     width="930", height="555", viewBox="0 0 930 555")
    ET.SubElement(svg, "title").text = "Figure 3. Comparing S4 configurations"
    ET.SubElement(svg, "desc").text = (
        "Requests on the horizontal axis, replies on the vertical axis. The 16 paired "
        "configurations and the 16 graph matches intersect at Q = R = 9, mask 153."
    )
    ink, gray = "#17334D", "#446078"
    teal, orange, pale = "#70C6B9", "#B7441B", "#E6EDF3"

    def box(x, y, w, h, color, radius=0):
        ET.SubElement(svg, "rect", x=str(x), y=str(y), width=str(w), height=str(h),
                      fill=color, rx=str(radius))

    def text(x, y, content, size=15, color=ink, bold=False, align="start"):
        node = ET.SubElement(svg, "text", x=str(x), y=str(y), fill=color)
        node.attrib.update({"font-family": "DejaVu Sans, sans-serif", "font-size": str(size),
                            "font-weight": "bold" if bold else "normal", "text-anchor": align})
        node.text = str(content)
        return node

    box(0, 0, 930, 555, "#FAFCFE", 12)
    text(32, 42, "S4 validation", 25, bold=True)
    text(221, 42, "All 256 association sets for profile P2", 18, gray)
    box(32, 57, 863, 1, "#D5E0EB")
    for row in rows:
        mask = int(row["mask"])
        r, q = divmod(mask, 16)
        match, pair = int(row["graph"]), int(row["paired"])
        color = orange if pair and match else ink if pair else teal if match else pale
        x, y = 81 + q * 25, 82 + r * 25
        box(x, y, 23, 23, color, 2)
        if int(row["exact"]):
            ET.SubElement(svg, "path", d=f"M{x+5} {y+12} l4 4 l9 -10", stroke="white",
                          fill="none", **{"stroke-width": "2.5"})
    for i in range(16):
        text(92.5 + 25 * i, 503, i, 13, gray, align="middle")
        text(69, 98 + 25 * i, i, 13, gray, align="end")
    text(280, 532, "Request mask Q", 16, bold=True, align="middle")
    text(30, 281, "Reply mask R", 16, bold=True, align="middle").set(
        "transform", "rotate(-90 30 281)")
    graph = sum(int(row["graph"]) for row in rows)
    paired = sum(int(row["paired"]) for row in rows)
    both = sum(int(row["paired_graph"]) for row in rows)
    text(520, 102, "Which models pass?", 21, bold=True)
    for y, color, label, count, note in [
        (131, ink, "Paired links", paired, "Each request has a matching reply."),
        (207, teal, "Expected graph", graph, "Only the replies determine the arcs."),
        (283, orange, "Both checks", both, "Q = R = 9 gives the target, mask 153."),
    ]:
        box(520, y, 19, 19, color, 2)
        text(550, y + 16, label, 17, bold=True)
        text(877, y + 16, count, 18, bold=True, align="end")
        text(520, y + 43, note, 15, gray)
    box(516, 357, 380, 123, "#E4F3F0", 8)
    text(534, 388, f"{graph - both} incorrect graph matches", 18, "#005A54", True)
    text(534, 416, "Mask 157 retains the old request q21.", 15)
    text(534, 440, "Its graph matches mask 153 because", 15)
    text(534, 462, "the set of replies is unchanged.", 15)
    ET.indent(svg)
    ET.ElementTree(svg).write(destination, encoding="utf-8", xml_declaration=True)


def render(results, evidence):
    with (results / "enumeration.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    checks = load(results / "patch-review.json")
    draw(rows, evidence / "figure3.svg")
    lines = [
        "# S4 validation results", "",
        "## Table 1 · Independent candidate reviews", "",
        "| Candidate | Missing | Extra | Unsupported edit | Graph matches | Decision |",
        "|---|---|---|---|---|---|",
    ]
    for item in checks:
        cells = [item["case"]]
        cells.extend(", ".join(item[k]) or "–" for k in ("missing", "extra", "unsupported"))
        cells += ["Yes" if item["graph_ok"] else "No", "Ready" if item["ready"] else "Return"]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "Ready means eligible for human review. Each row starts from its own baseline.",
                  "", "## Table 2 · Validation criteria on the same 256 candidates", "",
                  "| Criterion | Pass | Incorrect passes |", "|---|---:|---:|"])
    labels = {"built": "Graph construction", "count": "Four directed links",
              "paired": "Every direction paired", "one_peer": "Paired, one EA per AA",
              "coverage": "All required links present", "graph": "Expected graph",
              "count_graph": "Four links and expected graph",
              "paired_graph": "Paired and expected graph", "exact": "Exact relationship set"}
    for key, label in labels.items():
        passing = [row for row in rows if int(row[key])]
        wrong = sum(1 - int(row["exact"]) for row in passing)
        lines.append(f"| {label} | {len(passing)} | {wrong} |")
    different = sum(int(r["mutant_diff"]) for r in rows)
    lines += ["", "## Figure 3 · Intersection of pairing and graph checks", "",
              "![Pairing and graph comparison on all 256 masks](figure3.svg)", "",
              "## Propagation rule test", "",
              f"The modified rule changes {different} graphs. The other {len(rows)-different} "
              "are the paired configurations. With q21 present and r21 missing, the modified "
              "rule still adds a dependency from E1 to A2.", ""]
    (evidence / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
