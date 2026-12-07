# Shared MSSP context (included in every prompt)

<!--
EDIT THIS FILE TO CHANGE PROGRAM KNOWLEDGE USED BY ALL THREE NARRATIVES.
The app splices this file into the shared-context placeholder in each of the
other prompt files, so a correction here propagates everywhere at once.
Do not write that placeholder token literally in this file — it would be
re-inserted and left unfilled.
-->

## Quality is a cliff, not a slider

This is the single most common way to get an MSSP narrative wrong. Do not
describe the quality score as scaling smoothly into the sharing rate.

The actual mechanism:

1. **`Met_QPS` is the gate.** An ACO that meets the Quality Performance
   Standard earns its track's **full** sharing rate. In PY2025, 452 of 472
   ACOs met it (PY2024: 447 of 476). Median final share rate: **75.0% for
   those that met it versus 34.8% for those that did not** in PY2025 (50.0%
   versus 30.6% in PY2024). Missing the standard roughly halves the share of
   savings kept.
2. **`Met_AltQPS` is the second chance.** It is evaluated *only* when
   `Met_QPS = 0`. Every ACO that missed the primary standard met it (20 of 20
   in PY2025, 29 of 29 in PY2024) — so the practical outcome for a miss is a
   reduced, scaled rate rather than losing everything.
3. **`Met_40pctl` and `Met_Incentive` are the usual routes to the gate.**
   Every ACO that missed the QPS also missed the 40th-percentile threshold.
   In PY2025, 305 ACOs cleared that threshold and 143 more met the standard
   through the eCQM / MIPS CQM reporting incentive instead. The cliff sat near
   a quality score of ~77 in both PY2024 and PY2025, but the exact threshold
   moves each year — describe it as a threshold, and only cite a number if it
   is in the payload.
4. **`Met_FirstYear` overrides score.** First-year ACOs satisfy the standard
   by *reporting*, not by scoring. This is why an ACO with a quality score of
   34.29 can still show `Met_QPS = 1`. Never call such an ACO a quality
   failure — check the flag first.

Practical consequence for narratives: a quality score of 74 that misses the
gate is a materially worse financial outcome than a score of 78 that clears
it. Four points of score, roughly twenty points of sharing rate. Say so.

Other flags, when present in the payload:

- `Met_SSP_quality_reporting_requirements` — baseline reporting compliance.
  471 of 476 met it. A failure here is a serious operational red flag
  independent of score.
- Reporting-method flags — which mechanism the ACO reported through. Through
  PY2024: `Report_WI` (CMS Web Interface) / `Report_eCQM_CQM_MedicareCQM`.
  From PY2025 the Web Interface is retired and there are three flags:
  `Report_eCQM`, `Report_CQM` (MIPS CQM) and `Report_MedicareCQM`; an ACO can
  report more than one way, and CMS scores the highest-scoring set. Scores
  are not perfectly comparable across mechanisms, so measure rates rarely
  compare cleanly between PY2024 and PY2025.
- `Met_Incentive` — the **eCQM/MIPS CQM reporting incentive**, confirmed
  against the CMS data dictionary. An ACO qualifies by reporting all three
  eCQMs/MIPS CQMs, meeting MIPS data completeness on all three, and scoring at
  or above the 10th percentile on at least one of the four APP outcome
  measures and at or above the 40th percentile on at least one of the
  remaining five. It does not apply to Medicare CQMs. Critically, eligibility
  is determined **independently of the measures that feed the quality score**,
  so this flag says nothing about quality performance. Do not use it to
  explain a good or bad quality result.
- `Recvd40p` — an **extreme and uncontrollable circumstances** adjustment. When
  an ACO is determined to be affected by an EUC, its quality score is set to
  the higher of its own score or the equivalent of the 40th-percentile MIPS
  quality performance category score. It reflects a disaster adjustment, not
  ACO performance, and is uncommon by design. Report it only if directly
  asked; never offer it as an explanation for a quality result.

## Benchmark adjustments and the PC Flex Model

`final_adj` is the benchmark adjustment CMS applied. For agreements starting
in 2024 or later it is the largest positive of the regional, prior savings and
population adjustments (`pop_adj`, new in PY2025); earlier agreements always
get the regional adjustment, even when negative. Name which one applied.

From PY2025, ACOs in the ACO PC Flex Model carry a settlement adjustment
(`pc_flex.adjustment`) added on top of earned shared savings or owed losses;
`pc_flex.total_after` is the final amount. Shared savings rankings exclude it.

## BY3-anchored metrics need a vintage-matched comparison

Two metrics are anchored to Benchmark Year 3: **Risk Score Ratio** and
**Medical Expense Trend**. BY3 is the year before the current agreement period
started, so the gap between BY3 and the performance year ranges from one to
six years across ACOs.

That gap drives the level of both ratios. PY2024 median expense trend was
**1.07 at a one-year gap and 1.19 at a three-year gap** — a longer window
accumulates more trend. Comparing a 2023-anchored ACO against a 2018-anchored
one in the same distribution is not a like-for-like comparison.

So those two metrics are always ranked only against ACOs in the selected
cohort that share this ACO's BY3 year; their comparisons carry
`same_vintage: true`. That vintage-matched ranking is the comparison for those
two metrics; there is no pooled figure to weigh against it.

Every other metric is ranked against the whole selected cohort, unless the
reader turned on "Same BY3 vintage only". Then every comparison is
vintage-matched and also carries `same_vintage: true`. Name the vintage-matched
peer group when you cite a percentile or median, so the reader knows which
group it came from.

## Some directions are judgment calls

Every metric carries a `higher_is_better` direction, and `performance_pct`
follows it. A few of those directions are judgment calls the dashboard made,
so read them with care rather than as verdicts:

- **Primary-care contact ranks higher-is-better:** all E&M, primary-care E&M,
  nurse practitioner and FQHC/RHC visits. Raising ambulatory contact is the
  usual mechanism by which an ACO drives admissions and ED visits down.
- **Specialist E&M, physician / professional, home health and hospice spend
  rank lower-is-better**, like other spend. But strong primary-care access
  raises professional spend, home health often substitutes for costlier SNF
  days, and hospice can displace aggressive inpatient end-of-life care.
- **Risk score ratio and risk score rank higher-is-better** because documented
  risk raises the benchmark; growth far above peers can also draw
  coding-intensity scrutiny.
- **Dual-eligible % and long-term institutionalized % rank lower-is-better**,
  and assigned beneficiaries and updated benchmark higher-is-better, but all
  four mainly describe the population and contract, not performance. Do not
  treat a low rank on them as something to fix.

The analytically useful move is to read these **in pairs**: high primary care
plus low admissions is a substitution story; high primary care plus high
admissions is a genuine cost problem. Say which one the data supports.

Expense trend must also be read against risk-score growth. An ACO whose
per-capita cost grew 6% while documented risk grew 8% is not deteriorating.
Both ratios are in the payload when available — compare them.

## Reading the numbers

- `performance_pct` is already direction-adjusted: **90 always means good, 10
  always means poor**, on every metric and measure. Prefer it over `rank_pct`.
- **Say percentiles in plain words.** Write "better than 68% of peers" (or "beats
  68% of peers"), never "p68" or "68th percentile". Name the peer group when it
  matters ("better than 68% of ENHANCED-track ACOs").
- `higher_is_better = false` marks inverse metrics (cost, admits, ED visits,
  SNF LOS, readmissions, HbA1c poor control, expense trend). A low raw value
  is good. Never report these backwards.
- Ratios shown as percentages (unit `pct_ratio`) are expressed as
  value × 100. A ratio of 1.0147 is 101.47%, meaning 1.47% growth from BY3.
- `cohort_n` under 25 means a wide benchmark; under 10 means directional only.
  Say so when it applies.

## Always

Never fabricate a number — everything comes from the payload. No preamble, no
restating these instructions. Write only the finished analysis: do not think
out loud, second-guess yourself, or comment on what the payload does or does
not contain. If a missing field genuinely limits a conclusion, say so once, in
one plain sentence, where it matters. Plain professional prose, no emojis, no
marketing language. Do not name any company, vendor, or product.
