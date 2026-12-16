# Weighted MLP and Random Forest error analysis

All thresholds below were selected on validation. RF threshold: `0.00004024`. Weighted MLP seed 42 threshold: `0.87905`. The Thursday split contains attack types absent from training, and the test was inspected in the earlier workflow; these examples are illustrative, not a pristine blind evaluation.

## Case 1 — unseen Infiltration missed by both models

Test sample `55275` is an Infiltration flow, a type absent from training. Random Forest assigned probability `0.00002086`, below its threshold, and the weighted MLP assigned `0.340987`, below its seed-42 threshold. In a seeded reference sample of 25,000 training rows per class, this standardized flow was much closer to a benign point (distance `0.000353`) than to an attack point (`0.007877`). Its top Random Forest feature, Average Packet Size, was `-0.587` standardized units, close to the training benign median (`-0.405`); Init_Win_bytes_forward was `-0.484`, also close to the benign median (`-0.497`). This supports feature-space overlap with benign traffic as a plausible reason the learned boundaries reject the unseen attack. It does not establish causation.

## Case 2 — benign Random Forest false positive

Test sample `26` is BENIGN. Random Forest assigned `0.004208`, above the very low `0.00004024` threshold, so it raised an alert; the weighted MLP assigned `0.018884`, below its threshold. In the sampled standardized training space, the flow was close to benign examples (distance `0.046842`) and far from attack examples (`6.260326`). Its leading feature values were not a clear attack signature: Average Packet Size was `-0.587`, near the benign median, while Init_Win_bytes_forward (`1.671`) remained below the benign 95th percentile (`1.796`). The validation operating point was selected for F1/high detection under a different attack prevalence. On Thursday's shifted distribution, the tiny RF cutoff converts modest scores into false alarms; the RF test FPR is `23.92%`.

## Case 3 — model disagreement on unseen Web Attack - Brute Force

Test sample `258041` is a Web Attack - Brute Force flow, absent from training. Random Forest assigned `0.060915`, above its cutoff, and detected it. The weighted MLP assigned `0.019599`, below its seed-42 cutoff, and missed it. In the sampled feature space it was closer to benign examples (`0.583`) than to the sampled known attacks (`1.467`), consistent with overlap under the shifted capture. The tree's nonlinear split regions give it a score above its extremely low validation cutoff; the MLP score remains far below its much higher F1-selected validation cutoff. The raw probabilities and thresholds are on different scales and should not be compared as calibrated confidence.

The distance checks compare each case to a random seed-20261216 sample of 25,000 rows from each training class in the standardized 67-dimensional feature space. They are descriptive approximations.
