# Deep Learning in Cybersecurity

**Astana IT University · Coursework and research project · 2026–2027**

## Phishing URL Detection

This course project will test whether a character-level CNN detects more phishing links on unseen domains than a lexical Random Forest at a comparable false-positive rate. Both models will assess the URL string locally. The evaluation focuses on new domains, false alarms and performance on separately sourced data.

| | Project scope |
| --- | --- |
| **Classical baseline** | Random Forest with handcrafted URL features |
| **Neural model** | Character-level 1D CNN in PyTorch |
| **Data** | Open, labelled phishing and legitimate URLs. Dataset selection is pending instructor approval. |
| **Evaluation** | Domain-disjoint splits, phishing recall and F1, precision–recall performance, false-positive rate and inference cost |

**Status:** The classical detector source is available in [baseline/](baseline/). CNN training and course experiment results are pending.

[Read the evaluation protocol](docs/evaluation-protocol.md)

## Course milestones

| Assessment | Due | Scope |
| --- | --- | --- |
| Assignment 1 | Week 2 | Data preparation and MLP-based intrusion detection |
| Assignment 2 | Week 4 | CNN for phishing URLs and LSTM or GRU for log sequences, with classical baselines and error analysis |
| Midterm | Week 5 | Research question, related-work matrix, data and baseline |
| Assignment 3 | Week 7 | Autoencoder, Transformer and model explainability |
| Assignment 4 | Week 9 | Robustness evaluation, deployment prototype, monitoring and model card |
| Endterm | Week 10 | Main experiments with at least three seeds, one ablation, robustness or distribution-shift evaluation and draft report |
| Final defense | Exam session | Reproducible demo, 6–10-page paper-style report, model card and 6–8-slide presentation in English |

Weeks follow the course syllabus. Submission dates are published in Moodle.

## Classical baseline

The [baseline/](baseline/) directory contains a snapshot of the thesis detector at commit `1614758` and its Windows demo launcher. It includes the Python training and inference pipeline, FastAPI, React and Streamlit interfaces, evaluation scripts, tests and project documentation.

Start with the [baseline README](baseline/README.md). Run commands from the `baseline/` directory so the code resolves data and model paths there. The setup instructions describe how to obtain PWD2021 and train the Random Forest locally.

Source: [Phishing Website Detector at commit 1614758](https://github.com/tnaluvv/phishing-website-detector/tree/1614758ad52a577f4fb2f2ccb7acb06194007258).

## Project files

| File | Purpose |
| --- | --- |
| [Evaluation protocol](docs/evaluation-protocol.md) | Research question, data split rules, baseline, ablation and reporting |
| [Ignore rules](.gitignore) | Local Python environments, datasets, checkpoints and experiment output |

## Reference

Le, H., Pham, Q., Sahoo, D., and Hoi, S. C. H. (2018). [URLNet: Learning a URL Representation with Deep Learning for Malicious URL Detection](https://arxiv.org/abs/1802.03162).
