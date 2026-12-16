# Deep Learning in Cybersecurity

**Phishing URL Detection** · Astana IT University · 2026–2027

This course project tests whether a character-level 1D CNN detects more phishing URLs on unseen domains than a lexical Random Forest at a comparable false-positive rate. Both models analyse the submitted URL as text without opening the website.

[Run the baseline](#run-the-baseline) · [Evaluation protocol](docs/evaluation-protocol.md) · [Course roadmap](docs/course-roadmap.md) · [Thesis baseline results](baseline/docs/results-and-discussion.md)

## Project status

| Component | Status |
| --- | --- |
| Random Forest | Training and inference source available in [baseline/](baseline/). The saved model is generated locally. |
| Detector demo | React frontend, FastAPI backend, Streamlit interface and Windows launcher available. |
| Character-level CNN | Planned in PyTorch. Training and course results are pending. |
| Course dataset | Selection pending instructor approval. PWD2021 is documented for reproducing the thesis baseline. |

The [thesis results](baseline/docs/results-and-discussion.md) document prior experiments and external benchmarks. The course comparison will report its own measurements after the evaluation protocol is fixed.

## Run the baseline

1. Clone this repository and open the `baseline/` folder.
2. Follow [Setup on a new machine](baseline/README.md#setup-on-a-new-machine-windows-powershell) to install the locked Python dependencies.
3. Follow [Prepare and train the current model](baseline/README.md#prepare-and-train-the-current-model) to obtain PWD2021 and train the Random Forest locally.
4. Follow [Run the standalone interface](baseline/README.md#run-the-standalone-interface-in-vs-code) to install the frontend dependencies and open the local demo. On Windows, use `Start Detector.cmd` after setup.

Dataset files and model weights are generated or downloaded during setup. The [data contract](baseline/docs/data-contract.md) gives sources, labels and provenance.

## Research design

The same registered-domain split will be used for both models. The vocabulary and any fitted preprocessing use training data. Thresholds are selected on validation data. The comparison will measure phishing recall, precision, F1, precision–recall performance, false alarms and inference cost. The [evaluation protocol](docs/evaluation-protocol.md) covers the three-seed neural runs, ablation and independent evaluation.

## Assignment 1: CIC-IDS2017 intrusion detection

The completed Assignment 1 materials are in [DLC_Assignment_1/](DLC_Assignment_1/). This separate project contains the six original notebooks plus two follow-up notebooks, saved results, figures, model checkpoints, Python source exports, requirements, work screenshots, and a report addendum. The raw dataset and virtual environment are not included.

## Repository guide

| Path | Contents |
| --- | --- |
| [baseline/](baseline/) | Classical detector, web interfaces, tests and scripts |
| [baseline/docs/](baseline/docs/) | Data provenance, thesis experiments and error analysis |
| [DLC_Assignment_1/](DLC_Assignment_1/) | CIC-IDS2017 intrusion-detection assignment and its artifacts |
| [docs/evaluation-protocol.md](docs/evaluation-protocol.md) | Course research question and experimental design |
| [docs/course-roadmap.md](docs/course-roadmap.md) | Assignments, milestones and final deliverables |

## References

- The classical baseline is adapted from the [Phishing Website Detector thesis repository at commit `1614758`](https://github.com/tnaluvv/phishing-website-detector/tree/1614758ad52a577f4fb2f2ccb7acb06194007258). This copy includes the Windows demo launcher.
- Le, H., Pham, Q., Sahoo, D., and Hoi, S. C. H. (2018). [URLNet: Learning a URL Representation with Deep Learning for Malicious URL Detection](https://arxiv.org/abs/1802.03162).
