# Dataset contract

Input CSV uses UTF-8 and unique `url,label` headers. Internal labels are **0 for
legitimate and 1 for phishing**. URLs require an explicit HTTP(S) scheme. The
training CSV loader rejects invalid records and conflicting normalized labels
with row context. Identical normalized records are deduplicated. Extra named
columns are ignored; malformed row widths fail.

## URL preprocessing, version 2

Normalization lowercases the scheme and IDNA host, strips outer spaces and
fragments, and maps a root path `/` to an empty path. Thus `https://host.example`
and `https://host.example/` have identical features, including with the same query.
Non-root paths, their trailing slashes, query strings, userinfo and explicit ports
are preserved. `/course` and `/course/` are not assumed to identify the same resource.

Training and prediction share these rules. Models and manifests must declare
`preprocessing_version=2`; previous artifacts are rejected and must be retrained.
Domains are grouped using the bundled Public Suffix List, including private
suffixes, with no network refresh. IPs and hosts without a registrable domain
group by host.

Seeded group splits target 60/20/20 percent of domains, not necessarily rows.
Each partition must have both labels. Dataset order cannot change the split.
The manifest records file and normalized-data fingerprints and duplicate counts.

## PWD2021: current experiment

Source: [Phishing Websites Dataset, Mendeley Data, version 1](https://data.mendeley.com/datasets/n96ncsr5g4/1).

Ariyadasa, Subhash; Fernando, Shantha; Fernando, Subha (2021),
"Phishing Websites Dataset", Mendeley Data, V1,
[doi:10.17632/n96ncsr5g4.1](https://doi.org/10.17632/n96ncsr5g4.1).
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Retrieved for this project on 2026-10-19.

The published `index.sql` contains 80,000 records: 50,000 legitimate and 30,000
phishing. Original labels already match the internal mapping: **0 legitimate,
1 phishing**. It contains a URL, an HTML filename, a label and a collection date
alongside the record ID. Only URL and label enter the training CSV. SQL is parsed
as text, never executed; HTML is not downloaded or used.

Raw SQL SHA-256:
`3de752bb74332c8f2c01cbc1355b6eda0e2a6d5bcf9a87fddf9b26b5bc8f1ccc`.
The source combines search/repository-derived legitimate pages with phishing
feeds. Record dates span December 2020 to November 2021. Historical source
labels are not a current safety assessment.

The importer validates the published five-column INSERT structure, normalizes
URLs, rejects invalid rows, removes every occurrence of conflicting normalized
labels, and deduplicates the remaining URLs. Unlike the training loader, it
writes rejected source rows to an audit file rather than requiring manual edits
to the original dataset.

The registered-domain groups `coursera.org`, `google.com`, `wikipedia.org`,
`github.com` and `example.com` are reserved in a separate holdout CSV, with their
original labels intact. They are absent from training, validation and the formal
test split. This is evaluation separation, not an inference allowlist: the model
does not automatically trust those domains or override their predictions.

For the recorded v2 import:

| Outcome | Rows |
|---|---:|
| Exported for the experiment | 77,753 |
| Reserved domain holdout | 1,829 |
| Duplicate occurrences removed | 393 |
| Invalid records rejected | 23 |
| Conflicting-label records rejected | 2 |
| Total source records | 80,000 |

The exported labels comprise 48,154 legitimate and 29,599 phishing rows.
Alongside `pwd2021-v2.csv`, the importer writes `.provenance.json`, `.holdout.csv`
and `.rejected.csv`. It refuses to replace existing outputs. The provenance
records source/output hashes, counts, attribution and excluded domain groups.

## PhiUSIIL: historical baseline

Source: [PhiUSIIL, UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset).

Prasad, A. & Chandra, S. (2024). PhiUSIIL Phishing URL (Website).
UCI Machine Learning Repository. [doi:10.1016/j.cose.2023.103545](https://doi.org/10.1016/j.cose.2023.103545).
License: CC BY 4.0. Donated March 3, 2024; individual collection timestamps are
not documented on the repository page. Retrieved on 2026-10-11.

UCI documents 235,795 records: 134,850 legitimate and 100,945 phishing URLs.
Its labels are **1 legitimate, 0 phishing**: its importer inverts them.
Only `URL` and `label` are imported; all lexical features are recomputed.
HTML features and precomputed corpus statistics are excluded.

In the downloaded CSV, all 134,850 legitimate URLs had an empty path. This
collection artifact makes the original URL-only experiment unsuitable as evidence
of performance on ordinary browser URLs. Its original run and
[report](first-experiment.md) remain historical records; the current experiment
uses PWD2021 separately rather than pooling the two sources.

Raw files and row-level reports remain ignored by Git. Never visit dataset URLs
as part of import, feature extraction or evaluation.
