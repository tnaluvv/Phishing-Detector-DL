# Implementation and verification notes

Date: 2026-10-11.

The approved plan was executed in an isolated managed Git worktree. Windows
PowerShell bookkeeping replaced the skill's Bash helper scripts; product behavior
is unchanged. Python 3.12 is required because the resolved NumPy/SciPy versions
require it. Jupyter was not installed, as explicitly requested. VS Code, its Python
extension and Git were already installed.

User additions to the initial plan were implemented: Pandas input processing,
Gradient Boosting comparison, a Streamlit interface, and PhiUSIIL import. The
interface uses the same feature implementation and saved model as the CLI.

An independent reviewer read all implementation files and the design/plan.
Reviewer Git commands were restricted by the sandbox, so review used file contents.
Three important findings received failing regression tests and fixes:

- Modern IDNA conversion preserves distinct Unicode domains such as `faß.de`.
- Ambiguous noncanonical numeric IP spellings are rejected explicitly, preventing
  alternate spellings from forming separate domain groups.
- Runtime version mismatches and sklearn pickle-version warnings reject the model.

The resulting local suite passed 51 tests, including Streamlit interaction,
label inversion, split isolation, artifact integrity, and full pipeline tests.
No live websites are fetched during feature extraction or prediction.

The strict IDNA policy rejects five PhiUSIIL rows (four nonconforming hyphenated
labels and one unsupported Unicode A-label). The source CSV is retained unchanged;
the local rejection report records source row numbers and reasons. This is an
input-policy exclusion, not evidence that those URLs are mislabeled or unreachable.

One minor review item is deferred: if a CSV has additional ignored columns, a
missing value solely in an ignored trailing column is accepted. Required `url`
and `label` values remain validated. This does not affect the two-column importer.

Review scope decisions: untrusted pickle execution is excluded because the app
loads only locally produced trusted models; this would be unsafe if that assumption
were changed. HTML/live-page detection is outside the URL-only milestone; this
limits detection of attacks with ordinary-looking URLs. No calibrated confidence
percentage or safety guarantee is displayed.
