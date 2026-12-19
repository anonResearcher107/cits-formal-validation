"""Verify, inspect or reproduce the C-ITS formal validation study."""
import argparse
import csv
import hashlib
import json
from contextlib import chdir
from pathlib import Path
import tempfile

import report
from usecase import verify

ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "usecase"
ARCHIVE = STUDY / "results"
EVIDENCE = ROOT / "evidence"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_files(source, generated):
    """Report the exact paths of omitted, surplus or differing outputs."""
    def hashes(folder):
        return {p.relative_to(folder): sha(p) for p in folder.rglob("*") if p.is_file()}
    expected, actual = hashes(source), hashes(generated)
    if not expected or expected != actual:
        differences = sorted(str(k) for k in expected.keys() | actual.keys()
                             if expected.get(k) != actual.get(k))
        raise ValueError(f"{source.name} comparison failed: {differences}")
    return len(expected)


def verify_archive():
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if sha(ROOT / name) != digest:
            raise ValueError(f"Checksum mismatch: {name}")
    verify.verify_patches()
    verify.verify_masks()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def profile_changes(engine):
    """Derive the two minimal edits and match them to the submitted controls."""
    controls = {p["case"]: p for p in report.load(STUDY / "patches.json")}
    changes = {}
    for case in ("onboard", "migrate"):
        patch = controls[case]
        old = engine.required(patch["base"])
        new = engine.required(patch["target"])
        delta = {"+" + link for link in new - old} | {"-" + link for link in old - new}
        assert delta == {op for op, _, _ in patch["edits"]}
        changes[case] = {"baseline": patch["base"], "target": patch["target"],
                         "add": sorted(new - old), "remove": sorted(old - new),
                         "preserve": sorted(old & new)}
    return changes


def mutation_witness(engine, output):
    """Rebuild the asymmetric example with the original and modified MAL rules."""
    original = (STUDY / "s4.mal").read_text(encoding="utf-8")
    rule = "recipients.validationBlocked"
    assert original.count(rule) == 1
    modified = output / "mutant.mal"
    modified.write_text(original.replace(rule, "senders.validationBlocked"),
                        encoding="utf-8", newline="\n")
    mutant = engine.LanguageGraph.from_mal_spec(str(modified))
    for profile in engine.PROFILES:
        target = engine.required(profile)
        assert engine.generate(mutant, profile, target)[1] == engine.expected_arcs(profile)
    edges = engine.required("P1") - {"r21"}
    normal = engine.generate(engine.LANG, "P1", edges)[1]
    changed = engine.generate(mutant, "P1", edges)[1]
    assert changed - normal == {("E1:replyUnavailable", "A2:validationBlocked")}
    assert not normal - changed
    return {"case": "onboard-omission", "links": sorted(edges),
            "original_arcs": sorted(normal), "mutant_arcs": sorted(changed),
            "extra_arcs": sorted(changed - normal)}


def regenerate(folder):
    """Isolate Toolbox logs and redirect its original output to this new run."""
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    results, evidence = folder / "results", folder / "evidence"
    evidence.mkdir()
    with tempfile.TemporaryDirectory() as work, chdir(work):
        from usecase import replay
        original_out, original_verify = replay.OUT, verify.RESULTS
        try:
            replay.OUT = results
            replay.main()
            verify.RESULTS = results
            verify.verify_patches()
            verify.verify_masks()
            save(evidence / "changes.json", profile_changes(replay))
            save(evidence / "witness.json", mutation_witness(replay, evidence))
            report.render(results, evidence)
        finally:
            replay.OUT, verify.RESULTS = original_out, original_verify


def reproduce(folder):
    folder = folder.resolve()
    if folder.exists():
        raise ValueError("Output already exists. Supply a new directory with --out.")
    if any(folder.is_relative_to(p) for p in (STUDY, EVIDENCE)):
        raise ValueError("Choose an output path outside usecase/ and evidence/.")
    verify_archive()
    regenerate(folder)
    n = check_files(ARCHIVE, folder / "results")
    k = check_files(EVIDENCE, folder / "evidence")
    print(f"PASS: {n} study files and {k} supplementary files match byte for byte.")
    print("Report:", folder / "evidence" / "report.md")


def inspect_mask(mask):
    if not 0 <= mask < 256:
        raise ValueError("Mask must be between 0 and 255.")
    with (ARCHIVE / "enumeration.csv").open(newline="", encoding="utf-8") as file:
        row = next(r for r in csv.DictReader(file) if int(r["mask"]) == mask)
    links = set(row["links"].split())
    target = {"q11", "q22", "r11", "r22"}
    return {"mask": mask, "Q": mask % 16, "R": mask // 16, "links": sorted(links),
            "missing": sorted(target - links), "extra": sorted(links - target),
            "tests": {k: bool(int(v)) for k, v in row.items() if k not in ("mask", "links")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("verify", help="check the archive with standard Python")
    run = commands.add_parser("reproduce", help="regenerate and compare all outputs")
    run.add_argument("--out", type=Path, default=ROOT / "runs" / "reproduction")
    mask = commands.add_parser("mask", help="inspect one of the 256 association sets")
    mask.add_argument("number", type=int)
    patches = {r["case"]: r for r in report.load(STUDY / "patches.json")}
    case = commands.add_parser("case", help="show a proposed update and its review")
    case.add_argument("name", choices=list(patches))
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use normal Python execution without -O or PYTHONOPTIMIZE.")
    try:
        if args.action == "verify":
            verify_archive()
            print("PASS: archive checksums and analytical checks agree.")
        elif args.action == "reproduce":
            reproduce(args.out)
        elif args.action == "mask":
            print(json.dumps(inspect_mask(args.number), indent=2))
        elif args.action == "case":
            reviews = report.load(ARCHIVE / "patch-review.json")
            result = next(r for r in reviews if r["case"] == args.name)
            print(json.dumps({"input": patches[args.name], "review": result}, indent=2))
    except ModuleNotFoundError as e:
        parser.error(f"{e}. Install the pinned packages with python -m pip install -r requirements.txt")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
