# External evaluation of the PWD2021 detector

## Protocol

The question is how often the deployed Random Forest detects phishing or raises
a false alarm on full URLs collected outside PWD2021. The reference experiment
used PWD2021 examples across training, validation and test. Its held-out false
positive rate was 1,300 / 9,636 (13.49%) and phishing recall was 4,236 / 5,850
(72.41%). The pilot uses a different collection process and class mix.

Keep the existing model, feature extraction, decision rule and abstention rule
fixed. Select the external examples before computing predictions. Record each
URL, its reference label (0 legitimate, 1 phishing), source and evidence date.
For phishing, use full addresses confirmed by JPCERT/CC. For legitimate
examples, use addresses published in official institutional materials. A
publication is evidence about the listed address at observation time. A single
label does not apply to all pages under the same hostname.

Use the same URL normalization and registered-domain grouping as the model.
Exclude conflicting normalized labels, remove duplicate URLs, and exclude
domain groups seen in any PWD2021 partition or used for development examples
such as Coursera. Inspect the numbers of distinct domains, class counts and the
distribution of root, path and query URLs before interpreting a comparison.

Run the deployed predictor without opening any of the submitted sites. Count
correct classifications, false alarms, missed phishing and abstentions by true
class and URL structure. For the application-level detection rate use detected
phishing divided by all phishing examples. For the application-level false alarm
rate use flagged legitimate URLs divided by all legitimate examples. Report
coverage alongside both rates. Precision and accuracy depend on the sampled
class proportions. The sample can reveal weaknesses on similar URLs. Estimating
rates for general web traffic would require a representative sample.

Keep row-level results local. Record source versions and hashes, the model and
split fingerprints, collection rules and aggregate outcomes here. If these
results inform a model change, use a fresh external cohort for the next
performance claim.

Sources: [PWD2021 collection methodology](https://data.mendeley.com/datasets/n96ncsr5g4/1)
and [JPCERT/CC confirmation and URL fields](https://blogs.jpcert.or.jp/en/2022/09/phishurl-list.html).

## November 2026 pilot

Study ID: `japan-2026-pilot`. JPCERT/CC confirmed the phishing addresses
during January 2026. For the legitimate references we retrieved two Japanese
financial publications on 10 November 2026. The date on a phishing row is
its confirmation date. For a legitimate row it is the date we observed the
published address in the directory. The target pages were never requested.

| Reference source | Candidate rows | Evaluated URLs |
| --- | ---: | ---: |
| [JPCERT/CC January incident list](https://github.com/JPCERTCC/phishurl-list/tree/e19b194b2d23f6c6ab532cf880c99b306992473e/2026) | 2,830 | 199 |
| [Japan FSA regional bank disclosure pages](https://www.fsa.go.jp/policy/chusho/shihyou.html) | 97 | 65 |
| [Regional Banks Association of Japan member directory](https://www.chiginkyo.or.jp/regional_banks/list/) | 61 | 45 |

The collector ranked normalized addresses by SHA-256 and retained one address
per registered domain and class. It took all eligible legitimate domains and up
to 200 phishing domains. The 310 selected addresses were on 310 distinct
registered domains. One phishing domain had appeared in PWD2021. Removing it
left 309 distinct domains with zero overlap across the three PWD2021 partitions
and five development domains. Ranking URLs before applying the domain cap
favors domains with many distinct reported URLs. Several domains may still
belong to the same campaign.

### Results of the deployed detector

| Reference label | Likely legitimate | Potential phishing | Inconclusive | Total |
| --- | ---: | ---: | ---: | ---: |
| Legitimate | 99 | 11 | 0 | 110 |
| Phishing | 109 | 90 | 0 | 199 |

The detector identified **90/199 (45.23%)** confirmed phishing URLs and
raised false alarms on **11/110 (10.00%)** legitimate URLs. It issued a verdict
for all 309 URLs. On this particular class mix, precision was 89.11%, F1 was
0.600 and accuracy was 61.17%. The internal PWD2021 test detected 72.41% of its
phishing URLs. The external cohort highlights a weakness on examples collected
under different conditions. The two samples differ in time, providers, sectors
and selection, so the difference cannot be attributed to a single cause.

| URL structure | Phishing detected / phishing | False alarms / legitimate |
| --- | ---: | ---: |
| Root | 18 / 46 | 6 / 44 |
| Path without query | 69 / 142 | 5 / 66 |
| With query | 3 / 11 | No legitimate examples |

The legitimate sample covers Japanese banking directories and disclosure pages.
The incident sample covers brands reported to JPCERT/CC. The different evidence
periods and regional focus limit generalization. For links with query parameters
the pilot measures detection on eleven phishing cases. Estimating false alarms
for this structure requires a further sample of legitimate query URLs.

The [error analysis](error-analysis.md) compares missed phishing and false alarms
with correct decisions inside each URL category and documents the follow-up
validation experiment.

### Reproduce the pilot

From the repository root, with the installed environment and PWD2021 run:

```powershell
.venv/Scripts/python.exe scripts/collect_external_pilot.py
.venv/Scripts/python.exe -m phishing_detector.cli evaluate-external --csv data/processed/external-pilot-2026.csv --run artifacts/pwd2021-v2 --name japan-2026-pilot
```

The collector uses pinned SHA-256 values for three source publications. It
reuses matching files in `data/raw/external-pilot-2026/` and fetches missing
publications. If a publisher replaces a file, an archived copy matching the
recorded checksum is needed to reproduce these numbers. Source-level counts
and hashes are saved in `data/processed/external-pilot-2026.provenance.json`.
The evaluator preserves an existing named report. To inspect the recorded
experiment, open **Research → External evaluation**.

| Artifact | SHA-256 |
| --- | --- |
| Input CSV | `fd14e48c30a3339cc11c266367c39985600186d5b6046a630f6a44961dc17f79` |
| Frozen model | `6e45dd4b700bb565d598d90ad84f95e64040123cd0a9d86a9f1aa5c779b8a37c` |
| PWD2021 split assignments | `f7a0002a7c20ce083bbb8b8147aa53cd410a65ab9c397c43c5e1c4a300f35527` |
