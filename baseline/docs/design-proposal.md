# Initial design proposal

Date: 2026-10-11
Status: Architecture and implementation approved by the user on 2026-10-11.

User scope update: use Pandas/NumPy, compare Logistic Regression, Random Forest
and Gradient Boosting, build a Streamlit interface, and use UCI PhiUSIIL with
URL-derived features. VS Code is the development environment; Jupyter is excluded.

## Agreed context

The approved thesis title is **Development of a Machine Learning-Based System for
Detecting Phishing Websites**. The project starts from scratch. The thesis will
be written in English, with explanations in Russian. University formatting and
assessment requirements have not been supplied yet.

## Approaches

1. **URL lexical features (recommended first milestone).** Extract structural
   features from a URL without network requests. This permits a small,
   reproducible pipeline but cannot inspect page content or prove legitimacy.
2. **URL and HTML features.** Add features from page content. This provides
   additional evidence but requires a controlled collection strategy and handling
   unavailable or changed pages. Consider after evaluating the baseline.
3. **Browser extension.** Provide detection during browsing. This adds integration
   work and is deferred until the underlying detector has been evaluated.

## Proposed first milestone scope

Use Python with scikit-learn for an offline training and evaluation pipeline.
Accept a documented CSV format with `url` and `label` fields, where `0` means
legitimate and `1` means phishing. Validate inputs, reject conflicting labels,
remove duplicates, and record split assignments.

Compare a majority-class dummy baseline, logistic regression, and a random
forest using the same data partitions. Choose a model using validation data;
evaluate the chosen configuration once on the held-out test data.

Separate data by registered domain using a versioned Public Suffix List so the
same domain does not appear in training and test data. Record the random seed,
dataset fingerprint, dependency versions, preprocessing configuration, and model
parameters. Use temporal evaluation later if reliable timestamps are available.

## Components and data flow

1. Dataset validation: CSV input to validated labeled records and a validation report.
2. URL feature extraction: validated HTTP(S) URL to deterministic numeric features.
3. Training: training records to preprocessing pipeline and model artifact.
4. Evaluation: held-out records and model to metrics and error examples.
5. Prediction: a URL and an explicitly loaded trained model to a predicted class.

Training and prediction must share the same feature implementation. No component
in the first milestone will fetch submitted websites. Invalid URLs produce clear
errors. Missing model artifacts produce a setup error, never a fabricated result.
Only locally produced, trusted model artifacts will be loaded.

## Demonstration interface

Provide a command-line interface for training, evaluation, and single-URL
prediction and a small local Streamlit web interface using the same saved model.
Any displayed probability must be described as a model estimate and its
calibration must be assessed before treating it as a confidence measure.

## Verification

Test feature extraction on ordinary and malformed URLs; dataset validation on
duplicates and conflicting labels; and partitioning for domain overlap. Add a
small synthetic integration fixture to check training, saving, loading, and
prediction consistency. Synthetic fixture metrics are not research results.

## Success criteria

- Reproduce an experiment from a documented dataset and configuration.
- Produce a saved model and machine-readable evaluation results.
- Report precision, recall, F1, a confusion matrix, and error analysis.
- Demonstrate prediction for a supplied URL with clear limitations.

No minimum accuracy is promised before collecting and evaluating real data.

## Next step

URL-only detection is approved as the first milestone. Review the implementation
plan before implementation. Select a real research dataset separately, recording
its provenance and permissions before using it for thesis experiments.
