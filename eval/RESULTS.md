# YojanaMitra Evaluation Results

> **Note:** Expected eligibility labels in `eval/profiles.json` are hand-derived from documented rules and must be reviewed by a team member against official portals (`myscheme.gov.in` and respective ministry sites). Extraction eval tests the deterministic offline fallback extractor (`extract_profile_fallback`).

## Headline Metrics (Slide-Ready)

| Metric | Dataset Size | Correct / Total | Accuracy |
| --- | ---: | ---: | ---: |
| Eligibility Engine (Deterministic) | 42 profiles | 122 / 122 | **100.0%** |
| Profile Extraction (HI / EN / Hinglish Fallback) | 32 sentences | 162 / 162 | **100.0%** |

## Eligibility Accuracy by Scheme

| Scheme ID | Correct / Total | Accuracy |
| --- | ---: | ---: |
| `atal_pension` | 17 / 17 | 100.0% |
| `ayushman_pmjay` | 12 / 12 | 100.0% |
| `igndps_disability` | 6 / 6 | 100.0% |
| `ignoaps_old_age` | 5 / 5 | 100.0% |
| `nmms_scholarship` | 9 / 9 | 100.0% |
| `nsp_post_matric_sc` | 10 / 10 | 100.0% |
| `pm_kisan` | 9 / 9 | 100.0% |
| `pm_mudra` | 7 / 7 | 100.0% |
| `pm_ujjwala` | 6 / 6 | 100.0% |
| `pmay_gramin` | 6 / 6 | 100.0% |
| `pmay_urban` | 6 / 6 | 100.0% |
| `pmfby` | 5 / 5 | 100.0% |
| `pmkvy` | 15 / 15 | 100.0% |
| `stand_up_india` | 6 / 6 | 100.0% |
| `sukanya_samriddhi` | 3 / 3 | 100.0% |

## Extraction Accuracy by Field

| Field | Correct / Total | Accuracy |
| --- | ---: | ---: |
| `age` | 30 / 30 | 100.0% |
| `annual_income` | 9 / 9 | 100.0% |
| `area_type` | 10 / 10 | 100.0% |
| `category` | 9 / 9 | 100.0% |
| `disability_percentage` | 2 / 2 | 100.0% |
| `gender` | 13 / 13 | 100.0% |
| `has_bank_account` | 9 / 9 | 100.0% |
| `has_disability` | 2 / 2 | 100.0% |
| `has_girl_child_under_10` | 2 / 2 | 100.0% |
| `has_lpg_connection` | 2 / 2 | 100.0% |
| `is_bpl` | 10 / 10 | 100.0% |
| `is_income_tax_payer` | 3 / 3 | 100.0% |
| `is_student` | 5 / 5 | 100.0% |
| `occupation` | 20 / 20 | 100.0% |
| `owns_agricultural_land` | 3 / 3 | 100.0% |
| `owns_pucca_house` | 4 / 4 | 100.0% |
| `state` | 29 / 29 | 100.0% |

## Failures

None! All evaluated checks passed.
