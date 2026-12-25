# Deep Learning in Cybersecurity

**Astana IT University · 2026–2027**

[Assignment 2](DLC_Assignment_2/) · [Executed notebooks](DLC_Assignment_2/notebooks/) · [Appendix A](DLC_Assignment_2/appendix_a/) · [Assignment 1](DLC_Assignment_1/) · [Web detector](baseline/)

## Assignment 2 · Operation Night Shift

Can a neural network reduce false alarms without missing more threats? We compare a character CNN with a TF-IDF classifier on URLs and a GRU with an event-count classifier on HDFS logs. Both baselines use logistic regression. Each model uses a threshold selected on validation data.

| Test set | Model | Average precision | F1 | False alarms | Missed positives |
| --- | --- | ---: | ---: | ---: | ---: |
| [34,963 URLs](DLC_Assignment_2/results/url_test.csv) | TF-IDF + LR | 0.99949 | 0.99777 | 15 | 51 |
| | Character CNN | 0.99933 | 0.99831 | **8** | **42** |
| [22,500 blocks](DLC_Assignment_2/results/hdfs_test.csv) | Event counts + LR | 0.94587 | 0.97914 | 26 | **2** |
| | GRU | 0.99275 | 0.98786 | **8** | 8 |

The CNN made fewer errors at the selected threshold, although TF-IDF ranked URLs slightly better by average precision. The GRU reduced false alarms at the cost of six more missed anomalies. Only 858 test blocks had event sequences absent from training. See the [overlap analysis](DLC_Assignment_2/results/hdfs_test_overlap.csv) before interpreting these results.

![HDFS model comparison](DLC_Assignment_2/figures/hdfs_model_comparison.png)

### Run the offline demo

From the repository root, use Python 3.12 and uv in PowerShell. The [saved models](DLC_Assignment_2/models/) are included. URLs are processed as text.

```powershell
cd DLC_Assignment_2
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe predict.py redteam_urls.csv demo_scores.csv
```

[Setup and replay guide](DLC_Assignment_2/README.md) · [Scoring CLI](DLC_Assignment_2/predict.py) · [Results](DLC_Assignment_2/results/) · [CISO brief](DLC_Assignment_2/results/ciso_brief.txt)

## Assignment 1 · Network intrusion detection

The [CIC-IDS2017 project](DLC_Assignment_1/) includes the original six notebooks, two follow-up notebooks, model checkpoints, figures, code exports and a report addendum.

## Phishing detector · Random Forest

The [original baseline](baseline/) includes a React frontend, FastAPI backend and Streamlit interface. Its PWD2021 experiments are separate from the Assignment 2 comparisons. See the [baseline results](baseline/docs/results-and-discussion.md), [original research plan](docs/evaluation-protocol.md) and [course roadmap](docs/course-roadmap.md).

## Run the baseline

1. Clone this repository and open the `baseline/` folder.
2. Follow [Setup on a new machine](baseline/README.md#setup-on-a-new-machine-windows-powershell) to install the locked Python dependencies.
3. Follow [Prepare and train the current model](baseline/README.md#prepare-and-train-the-current-model) to obtain PWD2021 and train the Random Forest locally.
4. Follow [Run the standalone interface](baseline/README.md#run-the-standalone-interface-in-vs-code) to install the frontend dependencies and open the local demo. On Windows, use `Start Detector.cmd` after setup.

Dataset files and model weights are generated or downloaded during setup. The [data contract](baseline/docs/data-contract.md) gives sources, labels and provenance.

## References

- The classical baseline is adapted from the [Phishing Website Detector thesis repository at commit `1614758`](https://github.com/tnaluvv/phishing-website-detector/tree/1614758ad52a577f4fb2f2ccb7acb06194007258). This copy includes the Windows demo launcher.
- Le, H., Pham, Q., Sahoo, D., and Hoi, S. C. H. (2018). [URLNet: Learning a URL Representation with Deep Learning for Malicious URL Detection](https://arxiv.org/abs/1802.03162).
