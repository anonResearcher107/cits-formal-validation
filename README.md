# Continuous threat modeling for C-ITS

Supplementary material for *Towards Trustworthy Continuous Threat Modeling: Formal Validation of Architectural Changes in C-ITS*.

When an authorization authority moves to a new validation service, the old request can remain in the model even though the availability graph looks correct. This repository reproduces that example and checks every possible set of request and reply links for two authorization authorities and two enrolment authorities.

**[Results and tables](evidence/report.md)** · **[Method and data guide](docs/method.md)** · **[MAL specification](usecase/s4.mal)** · **[Citation](CITATION.cff)**

![Figure 3. Of 16 configurations with the expected graph, one has the exact links required by profile P2.](evidence/figure3.svg)

## Check the evidence offline

Run these commands from the repository root using Python 3.12. They need no installed packages.

```sh
python3 artifact.py verify
python3 artifact.py mask 153
python3 artifact.py mask 157
python3 artifact.py case onboard-wrong-source
```

The first command validates the checksums, reads the saved MAL associations from both endpoints and checks the recorded results against independent calculations. Compare masks 153 and 157. Only 157 has the obsolete request `q21`, yet both pass graph comparison. The last command prints the evidence for a correct pair of links with the wrong reply clause.

## Reproduce the study

The tested environment is Linux x86-64, Python 3.12.16 and MAL Toolbox 2.11.0. Use the root [requirements.txt](requirements.txt) to install the pinned runtime dependencies. The initial install requires a package source. All experiments then run locally.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -s tests -v
python artifact.py reproduce
```

The replay generates graphs for all 256 configurations under both rules and evaluates the six updates. It checks the resulting files against the archive. The expected final status is

```text
PASS: 12 study files and 5 supplementary files match byte for byte.
```

Open `runs/reproduction/evidence/report.md` to see the regenerated tables and figure. The wrapper keeps the original results intact and refuses to overwrite an existing run. To choose another destination, use `python artifact.py reproduce --out runs/second`.

## What the tests establish

| Paper question | Finding | Inspect the evidence |
|---|---|---|
| RQ1 · Which errors escape graph comparison? | 16 configurations have the expected graph. Only one has the required links. | [256 configurations](usecase/results/enumeration.csv) · [Counts](usecase/results/summary.json) |
| RQ2 · Can valid profiles expose the altered rule? | The two rules agree on all 16 paired configurations and disagree on the other 240. | [Original language](usecase/s4.mal) · [Modified language](evidence/mutant.mal) · [Missing-reply example](evidence/witness.json) |
| RQ3 · What do relationship and evidence checks add? | Four of six updates pass the graph check. One retains an obsolete request and one cites the wrong clause. Two are ready for review. | [Proposed edits](usecase/patches.json) · [Decisions](usecase/results/patch-review.json) · [Required changes](evidence/changes.json) |

## Repository guide

- [usecase/](usecase/) contains the unmodified study files from the companion Overleaf project. The [profiles](usecase/profiles.json) define the three deployments. The [replay](usecase/replay.py) generates the instances and graphs. The [verifier](usecase/verify.py) independently checks the serialized records.
- [artifact.py](artifact.py) provides the command line interface, isolates new results and evaluates the mutation example. [report.py](report.py) builds the tables and the SVG view of Figure 3.
- [evidence/](evidence/) contains the five supplementary outputs. [SHA256SUMS](SHA256SUMS) covers these and the 18 study files.
- [tests/](tests/) contains regression tests. The [GitHub Actions workflow](.github/workflows/reproduce.yml) verifies the archive, runs the tests and publishes the regenerated outputs as a workflow artifact.

The examples are synthetic. Counts describe a bounded model with two possible partners for each authority and a single propagation rule. The study does not estimate operational failure rates. Ready means eligible for human review.

## Citation

The [citation metadata](CITATION.cff) preserve the manuscript's anonymous review format. Please identify the exact Git commit when reporting a reproduction.
