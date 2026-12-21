# Scheme Verification Checklist (`VERIFY.md`)

> **Purpose:** Manual verification sheet for all 15 schemes in [`data/schemes.json`](data/schemes.json).
> Do **not** guess values. Check every entry directly against its official government portal (and [myscheme.gov.in](https://www.myscheme.gov.in/)) before real-world use.

---

## 1. Master Verification Table (All 15 Schemes)

| Scheme ID | Field Marked `needs_verification` | Current Value in `schemes.json` | Official URL to Check | Verified value | Verified by / date |
| --- | --- | --- | --- | --- | --- |
| `pm_kisan` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`6000`) | https://pmkisan.gov.in/ |  |  |
| `pmfby` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`None`) | https://pmfby.gov.in/ |  |  |
| `ayushman_pmjay` | scheme-level (`needs_verification`) | scheme-level flag `true` (benefit_type=`insurance`, estimated_annual_value=`None`) | https://pmjay.gov.in/ |  |  |
| `ayushman_pmjay` | rule: `is_bpl` | `is_bpl == true` | https://pmjay.gov.in/ |  |  |
| `ayushman_pmjay` | rule: `annual_income` | `annual_income <= 250000` | https://pmjay.gov.in/ |  |  |
| `pmay_gramin` | rule: `is_bpl` | `is_bpl == true` | https://pmayg.nic.in/ |  |  |
| `pmay_urban` | scheme-level (`needs_verification`) | scheme-level flag `true` (benefit_type=`subsidy`, estimated_annual_value=`None`) | https://pmay-urban.gov.in/ |  |  |
| `pmay_urban` | rule: `annual_income` | `annual_income <= 900000` | https://pmay-urban.gov.in/ |  |  |
| `sukanya_samriddhi` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`None`) | https://www.nsiindia.gov.in/ |  |  |
| `pm_ujjwala` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`None`) | https://www.pmuy.gov.in/ |  |  |
| `atal_pension` | scheme-level (`needs_verification`) | scheme-level flag `true` (benefit_type=`cash`, estimated_annual_value=`None`) | https://npscra.nsdl.co.in/ |  |  |
| `ignoaps_old_age` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`2400`) | https://nsap.nic.in/ |  |  |
| `pmkvy` | rule: `occupation` | `occupation in ["unemployed", "student", "self_employed", "labourer", "artisan"]` | https://www.skillindiadigital.gov.in/ |  |  |
| `pm_mudra` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`None`) | https://www.mudra.org.in/ |  |  |
| `nsp_post_matric_sc` | scheme-level (`needs_verification`) | scheme-level flag `true` (benefit_type=`cash`, estimated_annual_value=`None`) | https://scholarships.gov.in/ |  |  |
| `nmms_scholarship` | rule: `age` | `age <= 19` | https://scholarships.gov.in/ |  |  |
| `igndps_disability` | *(none flagged)* | No `needs_verification` flag (last_verified=`2026-12`, estimated_annual_value=`3600`) | https://nsap.nic.in/ |  |  |
| `stand_up_india` | scheme-level (`needs_verification`) | scheme-level flag `true` (benefit_type=`loan`, estimated_annual_value=`None`) | https://www.standupmitra.in/ |  |  |
| `stand_up_india` | rule: `category` | `category in ["sc", "st"]` | https://www.standupmitra.in/ |  |  |

---

## 2. Schemes with `estimated_annual_value: null` (Non-Quantifiable / Variable)

The Benefit Stacking Optimizer (`core/stacking.py`) and UI **must NOT sum** these schemes into the estimated yearly cash total. They are listed separately with honest labels.

| Scheme ID | Name (EN) | `benefit_type` | `estimated_annual_value` | Reason / Note in `schemes.json` | Official URL | Verified value | Verified by / date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `pmfby` | Pradhan Mantri Fasal Bima Yojana (PMFBY) | `insurance` | `null` | Insurance cover value depends on crop and sum insured; listed separately and not summed. | https://pmfby.gov.in/ |  |  |
| `ayushman_pmjay` | Ayushman Bharat – PM-JAY | `insurance` | `null` | Cashless hospitalization cover (up to Rs 5L/year) is insurance, not direct income; listed separately and not summed. | https://pmjay.gov.in/ |  |  |
| `pmay_gramin` | Pradhan Mantri Awas Yojana – Gramin (PMAY-G) | `subsidy` | `null` | One-time housing grant (not recurring annual income); listed separately and not summed. | https://pmayg.nic.in/ |  |  |
| `pmay_urban` | Pradhan Mantri Awas Yojana – Urban (PMAY-U) | `subsidy` | `null` | One-time housing subsidy/grant (not recurring annual income); listed separately and not summed. | https://pmay-urban.gov.in/ |  |  |
| `sukanya_samriddhi` | Sukanya Samriddhi Yojana (SSY) | `subsidy` | `null` | Interest/tax benefit depends on annual deposit amount; listed separately and not summed. | https://www.nsiindia.gov.in/ |  |  |
| `pm_ujjwala` | Pradhan Mantri Ujjwala Yojana 2.0 (PMUY) | `in_kind` | `null` | In-kind LPG connection and periodic cylinder subsidy vary by usage and notification; listed separately and not summed. | https://www.pmuy.gov.in/ |  |  |
| `atal_pension` | Atal Pension Yojana (APY) | `cash` | `null` | Contributory pension payout starts at age 60 and depends on chosen slab (Rs 1,000-5,000/month); not summed for current annual benefit. | https://npscra.nsdl.co.in/ |  |  |
| `pmkvy` | Pradhan Mantri Kaushal Vikas Yojana (PMKVY 4.0) | `in_kind` | `null` | Free skill training and certification (non-cash benefit); listed separately and not summed. | https://www.skillindiadigital.gov.in/ |  |  |
| `pm_mudra` | Pradhan Mantri Mudra Yojana (PMMY) | `loan` | `null` | Repayable business loan (not a grant or annual income); listed separately and not summed. | https://www.mudra.org.in/ |  |  |
| `nsp_post_matric_sc` | Post-Matric Scholarship for SC Students | `cash` | `null` | Scholarship amount varies by course and hosteller/day-scholar status; verify exact amount on scholarships.gov.in. | https://scholarships.gov.in/ |  |  |
| `stand_up_india` | Stand-Up India Scheme | `loan` | `null` | Repayable enterprise loan (Rs 10L-1Cr, not a grant); listed separately and not summed. | https://www.standupmitra.in/ |  |  |

---

## 3. Schemes with Non-Null `estimated_annual_value` (Confirm Baselines)

| Scheme ID | Name (EN) | `benefit_type` | Current `estimated_annual_value` (INR/yr) | Official URL | Verified value | Verified by / date |
| --- | --- | --- | ---: | --- | --- | --- |
| `pm_kisan` | PM-KISAN Samman Nidhi | `cash` | 6000 | https://pmkisan.gov.in/ |  |  |
| `ignoaps_old_age` | Indira Gandhi National Old Age Pension Scheme (IGNOAPS) | `cash` | 2400 | https://nsap.nic.in/ |  |  |
| `nmms_scholarship` | National Means-cum-Merit Scholarship (NMMS) | `cash` | 12000 | https://scholarships.gov.in/ |  |  |
| `igndps_disability` | Indira Gandhi National Disability Pension Scheme (IGNDPS) | `cash` | 3600 | https://nsap.nic.in/ |  |  |
