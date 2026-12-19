# S4 validation results

## Table 1 · Independent candidate reviews

| Candidate | Missing | Extra | Unsupported edit | Graph matches | Decision |
|---|---|---|---|---|---|
| onboard-omission | r21 | – | – | No | Return |
| onboard | – | – | – | Yes | Ready |
| onboard-wrong-source | – | – | +r21 | Yes | Return |
| migrate-retain-old | – | q21, r21 | – | No | Return |
| migrate-stale-request | – | q21 | – | Yes | Return |
| migrate | – | – | – | Yes | Ready |

Ready means eligible for human review. Each row starts from its own baseline.

## Table 2 · Validation criteria on the same 256 candidates

| Criterion | Pass | Incorrect passes |
|---|---:|---:|
| Graph construction | 256 | 255 |
| Four directed links | 70 | 69 |
| Every direction paired | 16 | 15 |
| Paired, one EA per AA | 4 | 3 |
| All required links present | 16 | 15 |
| Expected graph | 16 | 15 |
| Four links and expected graph | 6 | 5 |
| Paired and expected graph | 1 | 0 |
| Exact relationship set | 1 | 0 |

## Figure 3 · Intersection of pairing and graph checks

![Pairing and graph comparison on all 256 masks](figure3.svg)

## Propagation rule test

The modified rule changes 240 graphs. The other 16 are the paired configurations. With q21 present and r21 missing, the modified rule still adds a dependency from E1 to A2.
