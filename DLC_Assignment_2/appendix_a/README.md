# Appendix A · Executed notebook cells

Each PNG is a browser screenshot of a locally rendered cell from the saved notebook. The figure heading and layout were added for readability. The execution number, Python source and displayed outputs come from the notebook. Long lines wrap, and any ellipses in table values are part of the saved display. The full prediction records are available in [results](../results/).

| Figure | Task | Notebook | Cell | Evidence |
|---|---|---|---|---|
| [A.1](A01_task1_in02.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [2] | URL labels and class balance |
| [A.2](A02_task1_in03.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [3] | URL format by class |
| [A.3](A03_task1_in04.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [4] | URL format and length distributions |
| [A.4](A04_task1_in05.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [5] | Domain split sizes and class balance |
| [A.5](A05_task1_in06.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [6] | Pairwise checks for domain leakage |
| [A.6](A06_task1_in08.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [8] | TF-IDF model selection on validation data |
| [A.7](A07_task1_in10.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [10] | URL normalization and examples |
| [A.8](A08_task1_in11.png) | 1 | [01_urls_baseline.ipynb](../notebooks/01_urls_baseline.ipynb) | In [11] | Validation performance after normalization |
| [A.9](A09_task2_in02.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [2] | Character encoding and sequence length |
| [A.10](A10_task2_in03.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [3] | Character CNN architecture and parameter count |
| [A.11](A11_task2_in04.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [4] | CNN training loop and early stopping |
| [A.12](A12_task2_in05.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [5] | CNN training history and selected checkpoint |
| [A.13](A13_task2_in06.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [6] | CNN learning curves |
| [A.14](A14_task2_in07.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [7] | Validation thresholds for both URL models |
| [A.15](A15_task2_in10.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [10] | Held-out domains · metrics and error counts |
| [A.16](A16_task2_in11.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [11] | CNN confusion matrix |
| [A.17](A17_task2_in12.png) | 2 | [02_char_cnn.ipynb](../notebooks/02_char_cnn.ipynb) | In [12] | URL model comparison |
| [A.18](A18_task3_in04.png) | 3 | [03_redteam.ipynb](../notebooks/03_redteam.ipynb) | In [4] | Ten synthetic URL scenarios and CNN decisions |
| [A.19](A19_task4_in04.png) | 4.1 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [4] | HDFS class balance and sequence lengths |
| [A.20](A20_task4_in05.png) | 4.2 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [5] | Stratified split by block |
| [A.21](A21_task4_in06.png) | 4.2 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [6] | Sequence overlap between training and test blocks |
| [A.22](A22_task4_in08.png) | 4.2 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [8] | HDFS sequence distributions |
| [A.23](A23_task4_in09.png) | 4.3 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [9] | Event counts and logistic regression |
| [A.24](A24_task4_in10.png) | 4.3 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [10] | Logistic regression model for HDFS blocks |
| [A.25](A25_task4_in11.png) | 4.4 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [11] | GRU architecture and event encoding |
| [A.26](A26_task4_in12.png) | 4.4 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [12] | GRU training loop |
| [A.27](A27_task4_in13.png) | 4.4 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [13] | GRU training history and selected checkpoint |
| [A.28](A28_task4_in14.png) | 4.4 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [14] | GRU learning curves |
| [A.29](A29_task4_in15.png) | 4.5 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [15] | Validation thresholds for the HDFS models |
| [A.30](A30_task4_in18.png) | 4.5 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [18] | All test blocks and unseen traces · metrics and counts |
| [A.31](A31_task4_in19.png) | 4.5 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [19] | HDFS model comparison |
| [A.32](A32_task4_in20.png) | 4.6 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [20] | Event shuffling and count preservation |
| [A.33](A33_task4_in22.png) | 4.6 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [22] | Average precision after shuffling |
| [A.34](A34_task4_in24.png) | 4.7 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [24] | Detected anomaly · write exception |
| [A.35](A35_task4_in25.png) | 4.7 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [25] | Detected anomaly · deletion error |
| [A.36](A36_task4_in26.png) | 4.7 | [04_hdfs_rnn.ipynb](../notebooks/04_hdfs_rnn.ipynb) | In [26] | Missed anomaly · redundant update |
| [A.37](A37_task5_in03.png) | 5.2 | [05_handover.ipynb](../notebooks/05_handover.ipynb) | In [3] | Command-line predictions for ten URLs |
| [A.38](A38_task5_in05.png) | 5.2 | [05_handover.ipynb](../notebooks/05_handover.ipynb) | In [5] | Command-line predictions for twenty HDFS blocks |
| [A.39](A39_task5_in06.png) | 5.3 | [05_handover.ipynb](../notebooks/05_handover.ipynb) | In [6] | Expected alerts per 10,000 inputs |
| [A.40](A40_task5_in07.png) | 5.3 | [05_handover.ipynb](../notebooks/05_handover.ipynb) | In [7] | Email scenario at one percent prevalence |
