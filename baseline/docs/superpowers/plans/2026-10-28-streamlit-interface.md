# Streamlit Interface Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for implementation and an independent final review. Checkboxes track completion.

**Goal:** Deliver polished Home, URL Checker and Research pages using existing Streamlit.

**Architecture:** app.py registers three file-based pages. Shared UI helpers and local CSS own presentation. Checker uses the existing prediction API; Research reads validated JSON reports.

**Tech Stack:** Python 3.12, installed Streamlit 1.65.0, Pandas, Altair and existing scikit-learn pipeline. No new dependencies.

**Spec:** docs/superpowers/specs/2026-10-28-streamlit-interface-design.md

## Global Constraints

- English product copy; Russian explanations.
- No new dependencies, website fetching, retraining or classification changes.
- Keep datasets and model binaries local.
- No per-URL confidence score.
- Relative model paths resolve from the repository root.

## Review Focus

- Home/navigation without local model files (Task 1).
- Invalid input/sample changes must clear unrelated old verdicts (Task 2).
- User URL text cannot inject HTML or become a live link (Task 2).
- Missing/corrupt/mismatched reports cannot display misleading metrics (Task 3).
- Mobile layout, keyboard focus and all result states remain usable (Task 4).

### Task 1: Landing and page shell

Files: app.py, views/home.py, src/phishing_detector/web_ui.py,
assets/interface.css, .streamlit/config.toml, tests/test_app.py.
Interfaces: configured_model_path() -> Path; page_intro(kicker: str, title: str,
description: str) -> None in web_ui.py. Native file pages are views/home.py,
views/checker.py and views/research.py, with checker/research URL paths.

- [x] Add/run an AppTest asserting Home has a Check a URL action, no URL input
  and no missing-model failure; expect FAIL against the old direct checker.
- [x] Implement native page registration, shared theme and responsive Home.
- [x] Verify the test and inspect the rendered page.

### Task 2: Checker and result state

Files: views/checker.py, web_ui.py, tests/test_app.py.
Interfaces: configured_model_path() and existing predict(url, model_path).
Keep submitted URL/result in non-widget session keys; samples set input and clear
result/error without calling predict.

- [x] Adapt old tests to checker navigation; add failed-submit-clears-result,
  sample-fill-without-submit and result-persistence cases. Run; expect FAIL.
- [x] Implement form, real spinner, three result cards, escaped URL/hostname
  details, synthetic labels and missing-model state.
- [x] Verify targeted tests with real synthetic fixture training and inference.

### Task 3: Research

Files: src/phishing_detector/research_reports.py, views/research.py,
tests/test_research_reports.py.
Interface: load_research_report(model_path: Path) -> dict with model_name,
synthetic, validation, test (dict or None), notes and split_counts. Unusable
manifest raises ValueError; optional invalid test report becomes None plus note.

- [x] Write/run failing real JSON-fixture tests for valid, absent, corrupt,
  cross-dataset/cross-model and synthetic reports.
- [x] Load manifest validation metrics and verify optional test identity and
  metric/count structure without deserializing the model.
- [x] Build comparison chart/table, labelled test metrics/confusion matrix and
  limitations. No hardcoded scores. Verify targeted tests and page states.

### Task 4: Delivery

- [x] Run complete pytest suite and review actual results.
- [x] Browser-check desktop/mobile Home -> Checker -> Research, exact Coursera
  URL, fictional phishing example, invalid input and keyboard navigation.
- [x] Independent review; resolve material findings with regression checks.
- [x] Update README and prepare delivery to feature/url-detector / PR #1. Final CI status is recorded in the PR checks.

## Execution notes

The user explicitly authorized implementation and GitHub update after choosing
Streamlit. Continue within that approval without another planning confirmation.
Reuse the attached worktree; native PowerShell replaces Bash bookkeeping.
Cosmetic checks are visual; tests cover meaningful state, input/report integrity.
