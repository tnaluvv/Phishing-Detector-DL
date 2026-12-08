# Streamlit interface design

Date: 2026-10-28. The user selected Streamlit after reviewing the Home / URL
Checker / Research proposal and authorized implementation and a GitHub update.

## Approach and intent

Give the thesis prototype a clear entrance, focused checking and readable research.
The chosen approach is native Streamlit pages with a shared theme: one Python
process, existing dependencies and native accessible widgets. A separate frontend
and Python API were considered; the user reserved this more complex option if
the Streamlit result is unsatisfactory.

## Experience

- Home is the default page: project identity, navigation, the heading "Assess a
  link before you click.", short explanation, primary "Check a URL" action,
  how-it-works anchor and a static URL anatomy illustration. Follow with Paste /
  Analyze / Review steps and a research invitation. It works without model files.
- URL Checker: labelled HTTP(S) input, Analyze URL action, fictional sample-fill
  buttons and real loading state. Results remain Likely legitimate, Potential
  phishing or Inconclusive, with text/icons and green/red/amber accents. Keep the
  checked URL visible and show the actual hostname. Escape user text; never turn
  submitted URLs into live links. Empty/invalid submissions and changed samples
  clear the previous verdict. Samples fill without auto-submitting. Preserve the
  last submitted input/result across page navigation in session memory only.
- Research: actual local selected-model information, validation comparison,
  held-out test metrics and confusion matrix when available. Separate validation
  from test. Label synthetic runs. Missing, corrupt or mismatched reports show
  an unavailable state rather than invented scores. No per-URL confidence score.

## Visual system and boundaries

English product copy; Russian explanations. Graphite/navy surfaces, off-white
text, turquoise accents, spacious typography, thin borders and modest corners.
Use local HTML/SVG illustration, no remote fonts/images/scripts. Prefer owned CSS
classes, keyed containers and native navigation/forms; no generated class hashes.
Support keyboard focus, contrast, reduced motion and a single-column mobile view.
No fake scanning, threat counters, registration, website fetching, retraining,
new dependencies or classification changes. Relative model paths resolve from
the repository root and PHISHING_MODEL_PATH remains supported.

## Verification and delivery

Check default landing/navigation, submissions, error/inconclusive states,
missing model/reports, synthetic labels, safe text and session-state behaviour.
Inspect desktop/mobile layouts and actual Coursera and fictional phishing results.
Run the full suite, independent review, commit/push the existing PR branch and
verify Windows/Linux CI. Keep datasets and model binaries local.
