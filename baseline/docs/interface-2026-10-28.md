# Streamlit interface delivery — 28 October 2026

The application now opens on a Home page explaining URL analysis, with a primary
action leading to the checker. Native Streamlit navigation connects Home,
URL Checker and Research. Local CSS and SVG assets provide a graphite/mint theme
without fetching external fonts, images or submitted websites.

The checker preserves the last submitted input and result during page navigation.
Examples fill the input without submitting; invalid input clears a previous
verdict. Results show the checked address and actual hostname as escaped text.
Error details use plain text to prevent invalid URLs becoming Markdown links.

Research presents validation comparisons and held-out results from the selected
run, with class labels, error counts and limitations. Report validation checks
metric arithmetic, class support, partition counts, and dataset/model/split
fingerprints. Missing or inconsistent evidence is not shown as verified scores.
Synthetic reports are visibly labelled.

## Verification

- Full local suite: **138 passed in 31.79 seconds** on Python 3.12.
- Independent review findings were addressed with failing-then-passing regression
  tests: error auto-links, inconsistent validation populations, and test reports
  lacking model/split identity. Streamlit's minimum supported version is 1.65.
- Browser checks covered Home, Checker and Research at desktop and 390-pixel
  widths, navigation, keyboard focus/submission, invalid input, and result layout.
  Neither narrow page inspection produced horizontal document overflow.
- The exact Coursera course URL returned **Likely legitimate**; the fictional
  `.test` sample returned **Potential phishing**. These are software regression
  examples, not independent evidence of detection accuracy.
- The selected model name wraps rather than being truncated in summary cards.

## Existing local report migration

New evaluation reports include `model_sha256` and `split_sha256`. Before adding
these fields to the existing local PWD2021 report, the original run fingerprints
were verified, all **15,486** saved test predictions were reproduced using the
unchanged estimator and split, and aggregate scores were checked for equality.
The previous report and a migration audit are retained in the ignored local run
directory. No training, model selection, URL preprocessing or classifier behavior
changed as part of this interface update. Dataset files, URL-level predictions
and model binaries remain outside Git.

GitHub Actions results are recorded on the pull request for each pushed commit.
