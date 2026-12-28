# Historical 2026 test data

This directory separates historical competition identity and test inputs from
the 2027 production configuration. It is not read by the application.

## Dataset inventory

| Dataset | Purpose | Provenance | Status |
|---|---|---|---|
| `registry.json` | Preserve the seven historical Metrix competition IDs and result sources | Metrix Competition API metadata, verified 2026-12-20 | Historical metadata; contains no player data |
| `weekly_101_1_synthetic_input.json` + `weekly_101_1_synthetic_expected.json` | Reproducible regression for the current 2026 101-1 implementation | Hand-authored synthetic values and hand-calculated expectations | Not an actual competition result or official acceptance result |
| `meikku_accepted_synthetic_input.json` + `meikku_accepted_synthetic_expected.json` | Preserve accepted round-total ordering and DNF data handling checks | User-supplied acceptance targets; other participants are synthetic and identities are anonymized | Partial, non-official regression input; not a full API capture |
| 2026 official Pro Tour results under 2026 rules | Independent historical validation | No independent, version-controlled source is currently available | Missing; do not generate expected results from the application output |
| 2026 placements rescored with the 2027 D scale | Non-official model comparison | Prior local comparisons are not an independent official source | Not a 2026 official result; no fixture expected values until source and provenance are verified |

The local Excel reports under `excel-export/` are not test inputs. They are
ignored by Git, include player data, and do not provide an independently
versioned source for expected results. Existing historical findings may be
used as analysis notes, not as official acceptance expectations.

## Privacy and reproducibility

Committed regression fixtures use synthetic player IDs and names. The
historical registry contains competition metadata only. Tests must not call
Metrix or depend on local configuration, result JSON, or Excel exports.

The 2027 templates intentionally contain no Metrix IDs until actual 2027
competitions are confirmed. Never copy IDs from `registry.json` into a
production configuration.
