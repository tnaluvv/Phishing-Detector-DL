# Error analysis of the Japanese external pilot

## Where did the detector fail?

The frozen PWD2021 Random Forest gave a verdict on 309 previously unseen
registered domains. It missed 109 of 199 confirmed phishing URLs (54.77%) and
flagged 11 of 110 legitimate banking URLs (10.00%). The unit of analysis is one
URL per domain in this pilot. A miss is a phishing URL classified as legitimate.
A false alarm is a legitimate URL classified as phishing.

| URL structure | Missed / confirmed phishing | Miss rate | Flagged / legitimate | False alarm rate |
| --- | ---: | ---: | ---: | ---: |
| Root | 28 / 46 | 60.9% | 6 / 44 | 13.6% |
| Path without query | 73 / 142 | 51.4% | 5 / 66 | 7.6% |
| With query | 8 / 11 | 72.7% | 0 / 0 | Unavailable |

Paths without a query account for 73 of the 109 misses (67.0%) and 142 of
the 199 phishing observations (71.4%). They provide the largest group of
missed cases to study. The highest observed miss rate occurs among the eleven
URLs with a query. There are no legitimate query controls in the pilot.

## Comparing errors with correct decisions

Each fraction below uses the number of reference URLs **within its own group**
as the denominator. These groups were examined after seeing the pilot results.
They describe associations and motivate follow-up experiments.

| Structure | Missed / phishing | Flagged / legitimate |
| --- | ---: | ---: |
| Root, no digit or hyphen anywhere in the URL | 27 / 28 | 4 / 37 |
| Root, at least one digit or hyphen | 1 / 18 | 2 / 7 |
| Path without query, with an account or authentication token | 13 / 16 | No examples |
| Path without query, without this token | 60 / 126 | 5 / 66 |

**Root pages.** Among the 28 phishing roots without digits or hyphens, the
detector caught one. It caught 17 of the 18 roots containing either character.
Yet 37 of the 44 legitimate roots also had neither character. A rule that
flags every such root would flag all 37 of those legitimate addresses. The
production model uses twelve lexical features, including counts of digits
and hyphens. Other features vary with these properties, so this comparison
cannot identify which individual feature caused a decision.

**Paths.** In the 142 phishing paths without a query, 16 contained a standalone
account or authentication token. The model missed 13 of these (81.3%) and 60 of
the remaining 126 (47.6%). There were no matching tokens in the 66 legitimate
paths. These legitimate examples are mostly institutional disclosure pages.
To measure false alarms on the proposed feature, a later cohort needs genuine
sign-in, authentication and account-management pages.

**False alarms.** Six legitimate roots and five legitimate paths were flagged.
All eleven had exactly three dots in the hostname. The same property occurred
in 91 of the 99 correctly classified legitimate URLs. Hostname dot count alone
therefore offers little separation within these banking addresses.

## One candidate change

The deployed extractor records the number of characters in the path and counts
of URL punctuation and digits. It discards the words in the path. We selected a
single additional binary feature for a paired experiment. It is true if the
path, after one percent-decoding pass and lowercasing, contains one of
`login`, `logon`, `signin`, `sign-in`, `auth`, `authenticate`, `account`,
`verify` or `verification`. A token has no adjacent ASCII letter or number on
either side. The hostname and query string are outside this feature. A word
such as `login` is also common in legitimate use. Each tree can use the token indicator together
with other features when choosing its splits. All 28 missed roots are outside its scope as a
direct signal.

Before examining candidate validation predictions we fixed the comparison:
fit the same forest with the same seed on the original 47,026 training records
and evaluate both models on the same 15,241 validation URLs. Keep the decision
and coverage rules fixed. Advance the candidate to a fresh external comparison
only if it detects more confirmed phishing paths without queries, improves
overall validation F1, does not increase the total number of legitimate
URLs flagged, and keeps the same coverage. This is a development decision.
PWD2021 validation was already used when selecting the original model. The
January pilot informed the choice of feature.

The source composition, reference dates, domain sampling bias and the absence
of legitimate query URLs limit the conclusions. See the
[external evaluation report](external-evaluation.md) for the aggregate counts
and sampling method.

## Paired validation results

The original model reproduced its recorded validation confusion matrix. Both
forests issued 15,241 verdicts. There were 5,624 phishing and 9,617 legitimate
references. Each before/after comparison uses the same URLs.

| Measure | Original Random Forest | With path token |
| --- | ---: | ---: |
| Phishing detected | 4,227 / 5,624 (75.16%) | 4,327 / 5,624 (76.94%) |
| Legitimate URLs flagged | 1,080 / 9,617 (11.23%) | 1,029 / 9,617 (10.70%) |
| F1 (phishing class) | 0.7734 | 0.7882 |
| Phishing paths without a query detected | 2,020 / 3,054 (66.14%) | 2,112 / 3,054 (69.16%) |

The candidate recovered 179 phishing cases previously missed and lost 79
previous detections. It cleared 150 previous false alarms and introduced 99
new ones. The resulting net changes were 100 additional phishing detections and
51 fewer false alarms. All four advance criteria were met.

**Legitimate no-query paths containing a token.** For path-only URLs containing the
token, the candidate improved phishing detection from 476/688 to 605/688.
False alarms on legitimate URLs in the same group increased from 47/487
(9.65%) to 85/487 (17.45%). In the remaining no-query paths, the candidate
detected 37 fewer phishing cases and raised 77 fewer false alarms. Changes can
occur on URLs where the token is absent because the forest was refitted with
the expanded feature set. This trade-off warrants a separate count of false
alarms on genuine account pages in the next comparison.

### Reproduction

Run with the project environment from the repository root:

```powershell
.venv/Scripts/python.exe scripts/analyze_pilot_errors.py
.venv/Scripts/python.exe scripts/experiment_path_token.py --output artifacts/research/path-token-reproduction
```

The first command reproduces the saved pilot decisions and checks them against
the labelled source rows. Its output contains aggregate counts only. The
second fits one research candidate in a new directory and records paired
transitions and source fingerprints in `validation-report.json`. The recorded
pilot prediction file has SHA-256
`ccd014a53d0ab54fdfc2080193c6f79782dec8a2845e8b517458de709f3f2bab`.
The candidate used for follow-up has SHA-256
`f86bab37553155db1207df03549d317b59f1d1c73405d7b00dd3600a3ded2f4c`.

## Follow-up comparison protocol

The candidate passed the development criteria. Its increased false alarm rate
on legitimate token-bearing paths motivates a second, paired external comparison.
Before scoring, freeze both models, both decision rules, the input CSV and the
sampling rule. Include a later month of JPCERT/CC confirmations and addresses
from independently maintained official directories. Retain published full
addresses and genuine query URLs. Record the sampling quotas, evidence dates
and any enrichment for account-related URLs.

Require zero domain overlap with the PWD2021 partitions, the five reserved
development domains and all 310 original January pilot candidates. Score the
same eligible URLs with both forests and report detections, misses, false
alarms and abstentions for each class. Count which individual outcomes switch
in either direction. Report query and token-positive controls separately.
The enriched class and URL mix determines the meaning of the aggregate scores.

**Locked follow-up input.** The collected CSV has SHA-256
`f530de8c697ef6ddae406d4e7525e988389aeada2517f2367dff0fc81e6a295f`.
It contains 200 JPCERT/CC July 2026 phishing references and 200 legitimate
controls listed for active US institutions in the NCES IPEDS 2024 directory.
Each row belongs to a distinct registered domain. Legitimate controls were
deliberately enriched for token-bearing paths and query strings. Of 200
legitimate controls, 21 have a matching token and 81 have a query, including
six with both. The phishing references have 21 token-bearing paths and nine
queries. The July confirmations and the 2024 institutional listings represent
different observation periods, regions and sectors.

The collector filters to original absolute HTTP(S) addresses on .edu
registered domains for the legitimate class. In each sampling stratum it
ranks eligible domains by SHA-256, then ranks eligible URLs within each
domain. It selected 21 legitimate token-bearing controls, 75 additional query
controls and 104 other legitimate URLs. The phishing sample was drawn by
domain with no feature enrichment. Directory listing is a proxy for legitimacy
at the time of publication. Source records are available from
[JPCERT/CC](https://github.com/JPCERTCC/phishurl-list/tree/e19b194b2d23f6c6ab532cf880c99b306992473e/2026)
and the [NCES IPEDS data center](https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx?gotoReportId=7&rtid=1&year=2024).

## Independent follow-up results

Both frozen models issued a verdict for all 400 URLs. The comparison used the
input and protocol committed at `e8f20e0`. Confirmed phishing and labelled
legitimate URLs each have a denominator of 200 for overall class rates.

| External outcome | Original Random Forest | With path token |
| --- | ---: | ---: |
| Confirmed phishing detected | 85 / 200 (42.5%) | 91 / 200 (45.5%) |
| Confirmed phishing missed | 115 / 200 | 109 / 200 |
| False alarms on legitimate controls | 20 / 200 (10.0%) | 22 / 200 (11.0%) |
| F1 on this balanced sample | 0.5574 | 0.5815 |

Ten previous misses became detections and four previous detections became
misses. Five previous false alarms were cleared and seven new ones were
introduced. The table below shows where the changes occurred.

| Stratum | Phishing detected, original → candidate | Legitimate false alarms, original → candidate |
| --- | ---: | ---: |
| Root | 3 → 3 of 14 | 0 → 0 of 15 |
| Path without query | 80 → 87 of 177 | 3 → 7 of 104 |
| Query | 2 → 1 of 9 | 17 → 15 of 81 |
| Matching path token, across all structures | 2 → 10 of 21 | 2 → 6 of 21 |
| No matching path token, across all structures | 83 → 81 of 179 | 18 → 16 of 179 |

Root, path and query form one partition. The two token rows form a separate
partition of the same 400 records. Only nine confirmed phishing URLs had a
query. Both the low counts and the deliberate enrichment of the legitimate
controls constrain any comparison across strata.

**Decision.** The research candidate recovered six additional phishing cases
overall. Four additional legitimate token-bearing URLs received a false alarm
in a group of 21. This repeats the direction of the validation trade-off on a
new source of legitimate URLs. The production checker continues to use the
original forest. Further model development should target the remaining misses
and measure its effect on real legitimate sign-in and account URLs. Any changes
informed by this follow-up will need a new cohort for independent evaluation.

### Replay the external comparison

The collector produces a CSV and a provenance file with the source snapshots,
counts, selection quotas and SHA-256 values. Exact replay requires the original
PWD2021 run, January input and frozen research candidate with its validation
report under `artifacts/research/path-token-v1/`. Row-level data and model
binaries are stored locally. On this installation the recorded comparison is in
`artifacts/research/followup-july-2026/`. Choose a new output directory for replay.

```powershell
.venv/Scripts/python.exe scripts/collect_followup_cohort.py
.venv/Scripts/python.exe scripts/compare_external_candidate.py --csv data/processed/external-followup-2026.csv --sha256 f530de8c697ef6ddae406d4e7525e988389aeada2517f2367dff0fc81e6a295f --output artifacts/research/followup-replay
```

The paired report has SHA-256
`e65a0c245fbd9bacbd66bfb09383b8347ec65660beef14ea7917963423b1cafc`.
