# Phishing Website Detector

**Thesis:** Development of a Machine Learning-Based System for Detecting Phishing Websites

## Project status

Working local research prototype: URL validation, domain-isolated data splits,
comparison of Logistic Regression, Random Forest and Gradient Boosting, held-out
evaluation, a standalone React interface backed by a local Python API, and the
original Streamlit interface. The current model uses PWD2021, with
legitimate full-path and query URLs. PhiUSIIL remains a historical baseline.

The thesis and project documentation are written in English. Working discussions
and explanations are in Russian. The target submission is May 2027.

The [Results and discussion chapter](docs/results-and-discussion.md) brings together
the internal measurements, external cohorts and controlled feature experiments.

## Objective

Develop and evaluate a machine learning system for detecting phishing websites.
The project combines a literature review, documented data preparation,
reproducible experiments, error analysis, and a demonstrable application.
The approved first milestone uses lexical URL features without visiting the site.
See [the approved design](docs/design-proposal.md) and
[the implementation plan](docs/superpowers/plans/2026-10-11-url-detector.md).

## Run the standalone interface in VS Code

On a configured Windows machine, double-click **Start Detector.cmd** in the
project folder, or open that folder in VS Code and press **Ctrl+Shift+B**.
The launcher opens the home page in your default browser once the frontend
can reach the trained model. Leave the launcher window open during the demo.
Press **Enter** in that window to stop the services it started. Launching it
again while both services are running reopens the home page.

For manual startup, open two PowerShell terminals in the repository root.

**Terminal 1 — Python API:**

```powershell
.venv/Scripts/python.exe -m uvicorn phishing_detector.api:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend** (Node.js 24 LTS; run `npm.cmd ci` on first setup or
after the lock file changes):

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [the standalone app](http://127.0.0.1:5173). Choose **Check a URL**, paste
the complete address and select **Analyze URL**. Choosing an example fills in
the field; it does not submit it. No website is visited. The browser sends
the address to the local API in a POST body, and discards the result on reload.
Stop each terminal with Ctrl+C.

For a fresh checkout, follow **Setup on a new machine** and **Prepare and train
the current model** below. For an existing Python environment, install the
updated `requirements-lock.txt` before starting the API. The existing model
and reports work with both interfaces; there is no need to retrain just to
switch interfaces. The [health endpoint](http://127.0.0.1:8000/api/v1/health)
reports whether the configured model is ready. If it is missing, configure
`PHISHING_MODEL_PATH` or prepare the run, then restart the API.

The browser code lives in `frontend/src`. Edit the brand in
`components/Navigation.tsx`, the screens in `pages/`, and the theme in
`styles/` (paths relative to `frontend/src`). Model behavior belongs in
`src/phishing_detector`; the standalone client calls relative `/api/v1` routes.
See [the migration plan](docs/frontend-api-plan.md) for the contract.

Inside `frontend`, use `npm.cmd run build` to type-check and build the client.
To run the browser interaction tests, install the test browser once with
`npx.cmd playwright install chromium`, then use `npm.cmd run test:e2e`.
These tests run against controlled API responses; Python tests exercise real
trained fixtures.

## Run Streamlit in VS Code

Open the repository folder containing `app.py` and `.venv`, then open a PowerShell
terminal in that folder. If the environment and current model already exist:

```powershell
$env:PHISHING_MODEL_PATH = 'artifacts/pwd2021-v2/model.joblib'
.venv/Scripts/python.exe -m streamlit run app.py
```

Open `http://localhost:8501`. Stop the server with Ctrl+C. If that port is already
in use, append `--server.port 8502` and open `http://localhost:8502`.

The default model is `artifacts/pwd2021-v2/model.joblib`; `PHISHING_MODEL_PATH`
can select another compatible local run. The submitted site is never opened.
Old models must be retrained because URL preprocessing has changed.

## Interface

The app opens on **Home**, with a short introduction, an illustrative URL breakdown
and a **Check a URL** action. Use the top navigation (the menu on narrow screens)
to switch between Home, **URL Checker**, and **Research**.

The checker offers sample-fill buttons and keeps the last submitted result in
the current browser session while navigating between pages. Examples do not
submit automatically. The result includes the checked address and actual
hostname; submitted URLs are displayed as text. Invalid input clears the prior
verdict. No browsing history is saved and no target websites are fetched.

Both interfaces return **Inconclusive** for loopback addresses such as
`127.0.0.1`, `localhost` and `[::1]`. Links with a `/chat/{UUID}` path also
require training examples from at least five independent domains in each
class for that format. The PWD2021 training split has none. The result card
explains which condition applies.

Research reads the configured run's real validation and held-out test reports,
including errors and limitations. It labels synthetic runs and hides unavailable
or inconsistent scores. Test reports require matching dataset, model and split
fingerprints; older reports lacking run fingerprints are not displayed as verified
test evidence. New `evaluate` outputs include these fields. Do not add fingerprints
to an old report without verifying its saved predictions against the original
model and split. The default local PWD2021 report was verified before migration.

The interface uses Streamlit 1.65 or later (the lock file pins 1.65.0). Local CSS
and SVG assets require no external font or image service. The implementation is
described in [the interface design](docs/superpowers/specs/2026-10-28-streamlit-interface-design.md).

## Setup on a new machine (Windows PowerShell)

Python 3.12 is the tested runtime. VS Code with its Python extension is sufficient;
Jupyter is not required. Run commands from the repository root.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-lock.txt
uv pip install --python .venv/Scripts/python.exe --no-deps -e .
.venv/Scripts/python.exe -m pytest -q
```

Alternatively, create the environment with `python -m venv .venv` and use
`.venv/Scripts/python.exe -m pip install` in place of `uv pip install`.
On Linux/macOS, use `.venv/bin/python`.

## Prepare and train the current model

Download [PWD2021 index.sql](https://data.mendeley.com/public-files/datasets/n96ncsr5g4/files/dac80106-cc68-43c3-8810-96408c09fbbc/file_downloaded)
from the [authors' Mendeley Data record](https://data.mendeley.com/datasets/n96ncsr5g4/1)
and save it as `data/raw/pwd2021/index.sql`. The importer reads SQL as text;
it never executes SQL or visits dataset URLs. Attribution, labels, checksum and
reserved evaluation domains are described in [the data contract](docs/data-contract.md).

For a fresh checkout without existing import outputs or a trained run:

```powershell
.venv/Scripts/python.exe -m phishing_detector.import_pwd2021 --source data/raw/pwd2021/index.sql --output data/processed/pwd2021-v2.csv
.venv/Scripts/python.exe -m phishing_detector.cli train --csv data/processed/pwd2021-v2.csv --output artifacts/pwd2021-v2
.venv/Scripts/python.exe -m phishing_detector.cli evaluate --csv data/processed/pwd2021-v2.csv --run artifacts/pwd2021-v2
.venv/Scripts/python.exe -m phishing_detector.cli predict --url https://www.coursera.org/learn/cyber-threat-hunting --model artifacts/pwd2021-v2/model.joblib
.venv/Scripts/python.exe -m streamlit run app.py
```

Import and run outputs are protected against overwriting. Existing installations
only need the launch command above. For a new experiment, choose a new output
name and point `PHISHING_MODEL_PATH` to its model; preserve previous results.

## Evaluate a frozen model on external URLs

An external CSV has four columns: `url,label,source,observed_at`. Use 0 for a
legitimate URL, 1 for phishing, and a YYYY-MM-DD evidence date. Each label
should have a documented basis independent of the classifier. Use explicit
HTTP(S) addresses and keep private or dangerous URL-level files under
`data/processed/`.

From the repository root, collect the pilot CSV from the pinned source publications
and evaluate it against the existing PWD2021 model.

```powershell
.venv/Scripts/python.exe scripts/collect_external_pilot.py
.venv/Scripts/python.exe -m phishing_detector.cli evaluate-external --csv data/processed/external-pilot-2026.csv --run artifacts/pwd2021-v2 --name japan-2026-pilot
```

The command writes the report and per-URL decisions under
`artifacts/pwd2021-v2/external/japan-2026-pilot/`. Open **Research** in
Streamlit to inspect the class counts, abstentions and results by URL shape.
The Japanese pilot detected 90 of 199 confirmed phishing addresses and flagged
11 of 110 legitimate banking URLs, with a verdict on all 309 addresses.
See the [external pilot report](docs/external-evaluation.md) for sampling,
source evidence, reproducibility and limitations. The [error analysis](docs/error-analysis.md)
examines failures within URL categories and the resulting path-token experiment.
On a second, disjoint set of 400 domains, the candidate detected 91 of 200 phishing
URLs (baseline 85) and flagged 22 of 200 legitimate URLs (baseline 20). The
application uses the original model.

## URL handling and current results

`https://www.google.com` and `https://www.google.com/` now produce identical
features. Only the empty/root-path distinction is normalized: a trailing slash
on a non-root path may identify a different resource and is preserved. Query
parameters are retained. Invalid input is rejected.

Before predicting, the application checks whether the URL category (root, path,
or query) has at least five independent training domain groups in each class.
Otherwise it returns **Inconclusive**. This is a basic coverage check, not a
confidence score or a guarantee that an individual prediction is correct.

The current PWD2021 test result is **F1 0.74407 and accuracy 0.81183** for Random
Forest. See the [correction and experiment report](docs/url-correction-2026-10-19.md)
for the confusion matrix, false positives and regression checks. These numbers
are not directly comparable with the much higher
[historical PhiUSIIL results](docs/first-experiment.md): the datasets and test
populations differ, and PhiUSIIL had a strong legitimate-URL formatting bias.

## Research principles and repository contents

- Record data provenance, collection periods, labels, and usage permissions.
- Keep normalized duplicates and registered-domain groups out of different splits.
- Fit preprocessing on training data; select models on validation data only.
- Keep the final test set separate from development decisions.
- Report errors and limitations alongside aggregate metrics.
- Treat manual regression examples as software checks, not independent accuracy evidence.

`src/phishing_detector/` contains import, training and inference code;
`app.py` is the Streamlit interface; `tests/` contains software tests; `docs/`
contains the design, data contract and research reports.
See [experiment documentation](docs/experiments.md) for reproducibility details.
Raw datasets, URL-level reports, and model binaries remain local and ignored by Git.

## Limitations

Predictions are estimates, not guarantees of website safety. URL-only features
cannot detect every phishing page; historical labels may not describe a site's
current contents. Further work needs contemporary external data and error analysis.
Only load trusted, locally generated joblib models: pickle deserialization can
execute code, and artifact checks do not make an untrusted file safe.
