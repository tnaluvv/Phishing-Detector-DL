# Assignment 2 · Operation Night Shift

[Quick start](#quick-start-for-a-live-demonstration) · [Models](models/) · [Results](results/) · [Figures](figures/) · [Appendix A](appendix_a/)

| Task | Executed notebook | Evidence |
| --- | --- | --- |
| 1 | [URL split and TF-IDF](notebooks/01_urls_baseline.ipynb) | [Domain split](results/domain_split.csv) · [Format check](results/format_check.csv) |
| 2 | [Character CNN](notebooks/02_char_cnn.ipynb) | [Learning curves](figures/cnn_learning_curves.png) · [Test metrics](results/url_test.csv) |
| 3 | [Synthetic scenarios](notebooks/03_redteam.ipynb) | [Scored URLs](results/redteam_scored.csv) |
| 4 | [HDFS anomaly detection](notebooks/04_hdfs_rnn.ipynb) | [Test metrics](results/hdfs_test.csv) · [Order test](results/hdfs_order_test.csv) |
| 5 | [Handover](notebooks/05_handover.ipynb) | [Forecast](results/forecast.csv) · [CISO brief](results/ciso_brief.txt) |

## Experiment status

Tasks 1, 2, 4 and 5 have been run locally. Task 3 has been run on ten synthetic scenarios. The CNN and TF-IDF baseline were evaluated once on 34,963 held-out URLs. Keep the thresholds fixed for later tasks.

## Quick start for a live demonstration

Use Windows PowerShell, Python 3.12 and uv. Open the extracted directory containing `predict.py`. On a new machine, run these commands once. Reuse the existing environment on the development machine.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
uv pip check --python .venv/Scripts/python.exe
.\.venv\Scripts\python.exe predict.py --help
```

The requirements file uses PyPI for dependencies and a CPU wheel listing for PyTorch. Use Python 3.12 because the CSV reader uses itertools.batched. For the live defence go directly to Task 5 below. Training and the datasets are unnecessary. For a first run, use the included synthetic input and a new output file.

```powershell
.venv/Scripts/python.exe predict.py redteam_urls.csv demo_scores.csv
```

## Reviewing and reproducing the notebooks

1. Open the executed notebooks to read their saved outputs without running any code. For local replay, open this directory in VS Code, select the Python and Jupyter extensions and choose `.venv/Scripts/python.exe` as the kernel. Keep `experiment_io.py`, both model modules, `models/` and `results/` together.
2. For replay, place the original [PhiUSIIL from UCI](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset) CSV at `data/raw/PhiUSIIL_Phishing_URL_Dataset.csv` and the unmodified [HDFS_v1.zip from Zenodo](https://zenodo.org/records/8196385) at `data/raw/HDFS_v1.zip`. Use URLs as offline strings only.
3. Run 01, 02, 03, 04 and 05 in order. Notebook 01 reuses the original validation grid and format check when the pipeline exists. Notebook 02 uses `models/url_evaluation.json` for the original test comparison. Notebook 04 reconstructs missing local prediction tables from `results/hdfs_replay.npz` and the verified split. This file contains scores and fingerprints only. It excludes event sequences, identifiers and labels.
4. The saved thresholds take precedence. Replay compares validation values within 0.000001, verifies model bytes exactly and accounts for Windows versus Unix line endings in the original text artifacts. If a completed run is incomplete, restore the matching files before continuing.
5. To train an independent experiment, use a separate clean directory with the source files, notebooks, requirements, red-team CSV and original datasets. Start without models, processed files or results. Record the new run separately. The written conclusions, three case selections and CISO brief describe the original run and must be reviewed for a new experiment.

## Task 5 · Live CSV scoring

Open PowerShell in `DLC_Assignment_2` with the Python 3.12 environment described above. After replaying notebook 05 to create the local HDFS input, these commands replace the two saved outputs.

```powershell
.\.venv\Scripts\python.exe predict.py redteam_urls.csv results/handover_urls.csv --overwrite
.\.venv\Scripts\python.exe predict.py data/processed/hdfs_demo_20.csv results/handover_hdfs.csv --overwrite
```

For the instructor's file, supply the actual path and a new output name. Use quotes around paths containing spaces. Keep the case pack outside the submission.

```powershell
.\.venv\Scripts\python.exe predict.py "case_pack/new inputs.csv" "case_pack/scored.csv"
```

- Use a comma-delimited UTF-8 CSV with a header, one input per row and exactly one of `url` or `events`. Extra columns are preserved. Do not supply pre-existing `score` or `alert` columns. Use standard CSV quoting for fields containing commas.
- `url` selects the CNN. Strings are processed locally, without visiting the website. The CNN reads the first 75 characters. `events` selects the GRU. Use whitespace-separated IDs such as `E5 E22 E5` or a quoted Loghub field such as `"[E5,E22,E5]"`. The model reads up to 298 events. Unknown IDs use the UNK embedding.
- Output adds `score` (sigmoid output, not a calibrated probability) and `alert` (1 for a score at or above the corresponding saved threshold). Check the exit status and console summary. By default, existing output files are protected. Use `--overwrite` only for replaceable output files.
- Standalone scoring needs the environment, `predict.py`, `url_cnn.py`, `hdfs_gru.py` and four files in `models/`: `cnn.pt`, `gru.pt`, `url_thresholds.json`, `hdfs_thresholds.json`. Supply these locally from the training runs or the submission bundle. Git exclusions allow the seven named artifacts in models/ and ignore other model files. No training dataset or notebook is needed to score an incoming CSV.
- To regenerate all evidence, run the notebooks in numerical order, 01 through 05. Notebook 05 additionally uses notebook 03's reference scores and notebook 04's local split and saved test scores. It selects 20 test blocks uniformly without replacement (seed 42) and compares both CLI outputs to earlier predictions. Run notebook 05 first to create the local HDFS demo input. Keep the local block sample in `data/processed/`. Do not include the full datasets or instructor inputs.
- `results/handover_urls.csv` and `results/handover_hdfs.csv` are the two required outputs. `results/forecast.csv` and `results/ciso_brief.txt` support the report. For Appendix A capture the two executed CLI cells in notebook 05 with the commands, counters and first output rows visible.
- Run CSV contract tests with `.\.venv\Scripts\python.exe -m unittest -v test_predict test_experiment_io`.

## HDFS data and models · Tasks 4.1–4.7

Download HDFS_v1.zip from [Loghub on Zenodo](https://zenodo.org/records/8196385) to `data/raw/HDFS_v1.zip`. Run `notebooks/04_hdfs_rnn.ipynb` with the same Python environment. The notebook checks the archive, joins the preprocessed tables by BlockId and samples 150,000 blocks in a stratified draw with seed 42. The 70/15/15 block split also uses seed 42.

- `data/processed/hdfs_blocks.csv` stores ordered event IDs, labels, lengths and the fixed split locally. Keep both the archive and this file out of Git and the submission. Use only events as model input.
- `results/hdfs_sample.csv`, `results/hdfs_split.csv`, `results/hdfs_test_overlap.csv` and `figures/hdfs_overview.png` contain the summary for Appendix A.
- The 22,500 test blocks include 21,642 seen and 858 unseen sequences counted by block. The unseen subset is defined by full ordered sequences absent from train.

Keep `hdfs_gru.py` beside the README. On the first run the notebook trains a balanced Logistic Regression on 29 event counts and a single-layer GRU using only train vocabulary. The length cap of 298 covers every sampled trace. With 16-dimensional embeddings, 64 hidden units and a scalar output, the network has 16,305 parameters. Training uses Adam (0.001), batch size 256, seed 42, weighted BCE on logits and early stopping after two epochs without validation AP improvement. Epoch 3 was restored after 5 epochs. Validation F1 selected one threshold per model before scoring.

| Model | Subset | PR-AUC (AP) | F1 | FPR | False alarms | Misses |
|---|---|---:|---:|---:|---:|---:|
| Count LR | All | 0.945865 | 0.979136 | 0.1190% | 26 | 2 |
| GRU | All | 0.992755 | 0.987860 | 0.0366% | 8 | 8 |
| Count LR | Unseen | 0.889119 | 0.940171 | 2.7496% | 19 | 2 |
| GRU | Unseen | 0.973100 | 0.967359 | 1.0130% | 7 | 4 |

GRU had higher AP and F1 and fewer false alarms. Count LR missed fewer anomalies. Compare models within each subset because prevalence differs. Task 4.6 isolates the effect of shuffling the same events.

- `models/count_lr.joblib` includes the fitted event vectorizer. `models/gru.pt` contains the vocabulary, length, epoch and state dictionary. For GRU inference use `encode_events` and `batch_logits` from `hdfs_gru.py`, then apply sigmoid in float64.
- `models/hdfs_thresholds.json` stores the full-precision validation thresholds under `points`. An anomaly alert means score >= threshold. Keep these models and the thresholds for handover.
- Keep `data/processed/hdfs_test_scores.csv` locally with the frozen model files. It stores the original predictions by BlockId for replay and Task 4.7. Unseen metrics use a subset of these same predictions. Reopening the executed notebook requires no scoring. A fresh checkout without local artifacts will reproduce the run from scratch.
- `results/gru_history.csv`, `results/hdfs_validation.csv` and `results/hdfs_test.csv` contain the measured results. `figures/gru_learning_curves.png` and `figures/hdfs_model_comparison.png` summarize the run. Capture the executed model class, learning curves and test table for Appendix A.

### Order test and case review

Notebook 04 shuffles each block separately with seed 42. The count vectors stayed identical, but GRU average precision fell from 0.992755 to 0.067364. See `results/hdfs_order_test.csv`. Retain `data/processed/hdfs_shuffled_scores.csv` locally for replay. The original test scores remain unchanged.

Task 4.7 uses the original scores to examine two detected anomalies and one missed anomaly. See `results/hdfs_examples.csv` for their identifiers and notebook 04 for every event and its Loghub template. For Appendix A capture the order-test table and the three executed trace cells.

## Task 3 · Offline scenario check

Run `notebooks/03_redteam.ipynb` after notebook 02. It verifies the saved CNN and uses its locked validation threshold. The examples were drafted with AI assistance. They demonstrate model behavior and do not establish manual authorship under Task 3.1. The ten fictional scenarios in `redteam_urls.csv` are text inputs only. Do not visit or resolve them. Keep the original CSV for the Task 5 handover.

The scored table in `results/redteam_scored.csv` contains five simulated misses and five false alarms. Use the executed table cell for Appendix A. Scenario intent is hypothetical. This deliberately constructed set cannot estimate performance on real traffic.

## Task 2 · Character CNN

The 95th percentile of training lengths gives L = 75. The model sees an unchanged prefix of each URL. Its vocabulary has 71 observed characters, padding ID 0 and unknown ID 1. The 23,073 parameters cover a 32-dimensional embedding, 128 width-five filters and one linear output. Only complete windows contribute to the global maximum. Dropout is 0.3.

Training used seed 42, Adam at 0.001, batch size 256 and weighted BCE on logits (94,426 / 71,026). Validation AP peaked at epoch 6. Training stopped at epoch 8 with patience 2. Thresholds were selected by maximum validation F1 and checked independently using cumulative counts. Metric calculations for threshold selection and test evaluation use float64 to avoid rounding differences.

| Model | Validation threshold | Test AP | F1 | Precision | Recall | FPR | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF + LR | 0.145719 | 0.999492 | 0.997771 | 0.998986 | 0.996560 | 0.000745 | 15 | 51 |
| Character CNN | 0.395636 | 0.999328 | 0.998312 | 0.999459 | 0.997167 | 0.000397 | 8 | 42 |

The CNN made 16 fewer errors at the selected thresholds. TF-IDF ranked examples slightly better overall by AP. These are results on one PhiUSIIL split. They do not establish performance on live traffic.

- `models/cnn.pt` holds the state dictionary, vocabulary, length, best epoch, seed and fingerprints. Load the local checkpoint with `torch.load(..., map_location="cpu", weights_only=True)`. Use `CharCNN`, `encode` and `logits` from `url_cnn.py`, then apply sigmoid.
- `models/url_thresholds.json` records exact thresholds and model hashes. Use score >= threshold. Keep `models/url_evaluation.json` locally for replay.
- `results/cnn_history.csv` and `results/url_test.csv` contain the learning history and final aggregate metrics.
- `figures/cnn_learning_curves.png`, `figures/cnn_confusion_matrix.png` and `figures/url_test_errors.png` show training and error counts.
- Appendix A screenshots for Task 2 should include the executed class and parameter count, training loop, curves, and test table with the cell numbers visible.

## Task 1 validation results

The vocabulary and IDF weights are fitted on train only. We share the sparse feature matrices across three balanced logistic regressions. Each uses character 3–5 grams and seed 42. Original URLs retain their case. We rank by average precision (AP) for phishing, reporting trapezoidal PR area separately.

| Format | C | Validation AP | Trapezoidal PR area |
|---|---:|---:|---:|
| Original | 0.1 | 0.99858948 | 0.99858945 |
| Original | 1 | 0.99893596 | 0.99893594 |
| **Original** | **10** | **0.99911806** | **0.99911805** |
| Normalized | 10 | 0.94833188 | 0.94833057 |

The format check lowercases each input and removes the leading scheme, leading www. and one trailing slash. A fresh vocabulary and one refit at C = 10 reduced AP by 5.079 percentage points. This suggests the raw model benefits from dataset-specific formatting. Normalization also produces 119 shared strings across train and validation (149 validation rows). We retained the original domain assignments.

## Outputs
- `results/tfidf_validation.csv` records all three candidates, feature counts and solver iterations.
- `results/format_check.csv` compares both formats at the selected C. The change is normalized minus original in percentage points.
- `models/tfidf_lr.joblib` contains the selected original TF-IDF transformer and logistic regression in a single fitted pipeline (23.71 MB). The frozen pipeline is included. Task 2 used the original URL strings and the probability for class 1.
- The pinned scikit-learn 1.10.0 release emits future deprecation warnings for C and the dual liblinear solver. All fits converged within the iteration budget.
- `figures/url_comparison.png` compares URL lengths and formatting by class.
- `results/url_summary.csv` and `results/domain_split.csv` contain aggregate statistics.
- `data/processed/url_split.csv` maps zero-based source row IDs to splits. Regenerate it locally from the unchanged CSV. Keep the source data and row assignments out of Git and the submission.

The split uses the original Domain column and seed 42. The 70/15/15 target applies to domains. Subdomains of one parent site may still occur in different partitions. Keep repeated URLs within their domain groups. Fit all learned vocabularies on train only.

## Appendix B working record
OpenAI Codex assisted with interpreting the instructions, environment setup, notebook code, plots, split checks, TF-IDF training, validation model selection, normalization, result interpretation and model reload verification. For Task 2, Codex assisted with PyTorch setup, CNN implementation and training, checkpoint verification, threshold selection, the held-out comparison, plots and interpretation. For Task 3, Codex drafted the ten fictional cases, wrote and ran the offline scoring notebook, verified the table and drafted the interpretation. For Tasks 4.1 and 4.2, Codex helped prepare, split and independently verify HDFS data and draft the plots and interpretation. For Tasks 4.3–4.5, Codex assisted with implementing and training both models, reviewing the evaluation protocol, selecting thresholds on validation, verifying metrics and interpreting the comparison. For Tasks 4.6 and 4.7, Codex implemented the shuffle, checked count invariance and AP, selected three cases and drafted their explanations. For Task 5, Codex implemented and tested the CLI, prepared the demonstration notebook and forecast, and drafted the CISO brief. Codex also reviewed reproducibility, updated installation and replay safeguards and tested the demo. Codex also prepared the repository documentation, notebook captures and draft submission archive. Codex also checked source fingerprints against the saved checkpoints, fixed compatibility with the published line endings and assisted with the report, disclosure, packaging and individual defence practice.
