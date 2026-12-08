# Standalone web interface and Python API

The local prototype implements the design below. Home, URL Checker and Research share a React frontend; the Python API serves the same detector as Streamlit. Product copy is in English. See the [VS Code startup instructions](../README.md#run-the-standalone-interface-in-vs-code). The brand component and CSS theme can change independently of the API contract.

## User journey

| Screen | Main action and information |
| --- | --- |
| Home (`/`) | Introduce the detector, illustrate the parts of a fictional URL and offer one primary action, **Check a URL**. Keep a secondary link to the research. |
| URL Checker (`/checker`) | Paste a full address, select **Analyze URL**, then read the estimate, the analyzed address, the actual hostname and a short limitation. Examples fill the input. |
| Research (`/research`) | Show the deployed model, validation comparison, held-out errors and available external cohorts, with denominators and source limitations. Link to the thesis results chapter for experimental candidates. |

Start with the current graphite and mint palette. Use generous spacing, a single-column reading order on mobile, visible keyboard focus and a result title plus an icon for each verdict. Display submitted addresses as plain text. Give invalid input, an unavailable checker and insufficient model coverage distinct messages. Editing the address clears the old result. Ignore a late response to an earlier submission. Keep the last submitted result in memory during page navigation.

## Proposed repository layout

```text
frontend/
  src/
    pages/             Home, Checker, Research
    components/        Navigation, URL form, result card, research tables
    api/               Typed client for the local API
    styles/            Colors, typography, layout and focus states
  vite.config.ts       Development proxy for /api
src/phishing_detector/
  api/                 New FastAPI entry point, routes and response schemas
  evaluation.py        Shared inference and verdict construction
  urls.py              URL normalization
  research_reports.py  Internal experiment evidence
  external_report.py   External cohort evidence
tests/                 API contract and inference-parity tests
app.py, views/         Existing Streamlit reference application
artifacts/             Trusted local model and reports
```

React with TypeScript owns the screens. Vite runs the local frontend and builds its assets. FastAPI serves JSON. During development, the browser uses relative `/api/v1/...` paths and Vite forwards them to the loopback Python service. Proposed local ports are 5173 for the frontend and 8000 for the API.

## API contract

| Endpoint | Behavior |
| --- | --- |
| `POST /api/v1/check` | Accept JSON with a single text field `url`. Return the normalized URL, parsed hostname, verdict (`legitimate`, `phishing`, or `inconclusive`), model name, synthetic-run flag, limitation and reason when applicable. Return HTTP 422 for invalid input and 503 for an unavailable model. |
| `GET /api/v1/health` | Report service availability and model readiness. Home and Research can render their available content while the checker is unavailable. |
| `GET /api/v1/research` | Return aggregate internal and external results with provenance, denominators and report availability. A missing or inconsistent optional cohort has a visible status. |

Python receives the original input string and applies the existing normalization, coverage and feature rules. Verify and load the configured trusted run once per API process. Extract shared verdict construction for CLI, Streamlit and the API so they agree. Move model-path resolution out of the Streamlit helper into a UI-independent setting. Prediction operates on the URL text offline. Keep submitted addresses out of request paths, analytics and application logs. Raw URL lists and model files stay on the backend.

## Delivery milestones

1. **Approve the visual direction.** Review Home and Checker at desktop and phone widths, including the result after a real-looking sample submission.
2. **Connect one complete check.** Implement model readiness and the prediction endpoint. Wire a minimal form to the real model. Compare the response with the current detector on Coursera, the fictional .test example and a root-slash pair. Exercise invalid input, a missing model and an inconclusive fixture.
3. **Finish the user journey.** Implement Home, the responsive Checker and navigation. Verify keyboard submission, loading and retry states, and that a previous result cannot appear under a newly edited URL.
4. **Connect Research and rehearse the demo.** Load verified reports, compare displayed counts with the Python results and exercise a missing optional report. Document the two local launch commands and run automated checks plus a browser walkthrough from Home to the research evidence.

The first usable build is milestone 2. The existing Streamlit app provides a comparison during migration. Choosing the default demo interface comes after reviewing the working standalone version.

Framework references: [Vite guide](https://vite.dev/guide/) and [FastAPI application lifespan](https://fastapi.tiangolo.com/advanced/events/).
