# Reproduction guide

[Repository overview](../README.md) · [Generated report](../evidence/report.md)

## Profiles and link directions

The model covers the S4 validation exchange in [ETSI TS 102 941 V2.2.1, clauses 6.2.3.4.1 and 6.2.3.4.2](https://www.etsi.org/deliver/etsi_ts/102900_102999/102941/02.02.01_60/ts_102941v020201p.pdf). The three profiles, single active partner policy and lack of fallback are study assumptions.

For an authorization authority Aᵢ and enrolment authority Eⱼ, both link identifiers use the AA index first. Each link has two reciprocal fields in the saved MAL instance.

| Link | Direction | Source field | Inverse field | Clause |
|---|---|---|---|---|
| qij | Request from Aᵢ to Eⱼ | validators | senders | 6.2.3.4.1 |
| rij | Reply from Eⱼ to Aᵢ | recipients | issuers | 6.2.3.4.2 |

A reply requires a separate relationship even though MAL already exposes the inverse of each request. Counting the inverse as a reply would conceal a missing response.

| Profile | A1 uses | A2 uses | Serialized instance |
|---|---|---|---|
| P0 | E1 | Inactive | [P0.json](../usecase/results/P0.json) |
| P1 | E1 | E1 | [P1.json](../usecase/results/P1.json) |
| P2 | E1 | E2 | [P2.json](../usecase/results/P2.json) |

The adapter expands each assignment into both directions. The additions are the relationships required by the target but absent from the baseline. The removals are those present in the baseline but absent from the target. For P1 to P2, the expected update is `-q21 -r21 +q22 +r22`. The two A1 links must remain in place. The wrapper computes [both differences](../evidence/changes.json) and checks them against the complete onboarding and migration controls.

## Table 1 and RQ3 · Independent reviews

Each [patch](../usecase/patches.json) names a baseline, a target and a list of edits. Each edit is a signed link, a supporting profile and a clause. For example, `["+r21", "P1", "6.2.3.4.2"]` adds the reply from E1 to A2 during onboarding.

Additions must be absent from the baseline and justified by the target. Removals must exist in the baseline and cite it. Comparing the complete resulting set against the target also checks that the removal is authorized. Every link can be edited only once. Malformed or inapplicable operations stop the replay. The six controls are applicable, so the review records the missing links, extra links, unsupported edits and observed arcs for each one.

| Candidate | Expected decision | Reason |
|---|---|---|
| onboard-omission | Return | Missing reply r21 |
| onboard | Ready | Both links and clauses correct |
| onboard-wrong-source | Return | Correct graph and links, incorrect evidence for r21 |
| migrate-retain-old | Return | Both q21 and r21 retained |
| migrate-stale-request | Return | Correct graph, obsolete request q21 |
| migrate | Ready | The old exchange is removed and both new links are present |

Compare the two cases where graph comparison alone misses an error.

```sh
python3 artifact.py case onboard-wrong-source
python3 artifact.py case migrate-stale-request
```

Correcting the first requires changing the recorded clause. Correcting the second requires removing a relationship. Each trial starts independently, so a failed update cannot affect a later trial.

## Table 2, Figure 3 and RQ1 · Bounded enumeration

Bit positions 0 through 7 encode q11, q12, q21, q22, r11, r12, r21 and r22. For an integer mask m from 0 to 255, the request mask Q is m modulo 16 and the reply mask R is the integer quotient of m divided by 16. The desired pair indices 11 and 22 have weights 1 and 8. The target therefore has Q = R = 9 and m = 153.

The original rule follows replies. R = 9 fixes the graph, while all 16 choices of Q remain possible. Pairing requires Q = R. Combining both constraints leaves only m = 153. For a second counterexample, run `python3 artifact.py mask 150`. Both requests go to the wrong partners, yet the graph and total number of links match the target.

The [enumeration](../usecase/results/enumeration.csv) gives a separate column for each criterion. A value of 1 means that the configuration passes that criterion. The last column, mutant_diff, records a difference between the two generated graphs. Table 2 tests each criterion on the same population. Its rows are not cumulative filters.

## RQ2 · Testing the propagation rule

The original rule connects an EA's replyUnavailable step to the validationBlocked step of each AA receiving its replies. The modified rule follows senders, the inverse of requests. The two versions use compatible endpoint types, but one follows R and the other follows Q. The [worked example](../evidence/witness.json) removes r21 from P1, retaining q21. Only the modified rule still predicts a dependency from E1 to A2.

The wrapper checks all three intended profiles separately under the modified rule. The 256-mask experiment uses the full P2 roster, including partial link sets that the single-partner policy would reject. The 240 differing masks distinguish these two specific rules. More complex propagation policies would require their own tests.

## Reproduction boundaries

The wrapper regenerates nine model snapshots, the patch review, the enumeration and its summary under the run's results directory. It also writes the deterministic changes, altered rule, asymmetric example, Markdown report and SVG under evidence. Timing, environment paths and generated logs are excluded from the comparison.

Run from the repository root with assertions enabled. Use a fresh output directory for each run. The original paper script writes directly to its adjacent results folder, so use the wrapper to preserve the archive. If a checksum fails, inspect the reported path with Git before replaying. The checksums establish consistency with this archive. They cannot establish that an operator chose the correct deployment policy.
