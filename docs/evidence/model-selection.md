# Model selection record

All comparisons use 5-fold cross-validation on the **training split only**. The held-out test
split is used once per candidate, by the release gate.

**Iteration 1.** 160 tickets, word 1-2 grams, logistic regression. Held-out macro F1 0.679 and
security recall 0.600. The gate (macro F1 >= 0.70, security recall >= 0.80) rejected it. The
thresholds were left unchanged.

**Iteration 2.** 320 tickets and a feature comparison:

| Features | C | CV macro F1 | CV security recall |
|---|---|---|---|
| words (1-2) | 10 | 0.888 | 0.850 |
| characters (2-5) | 10 | 0.921 | 0.883 |
| words + characters | 1 | 0.929 | 0.883 |
| **words + characters** | **10** | **0.941** | **0.917** |
| words + characters | 30 | 0.937 | 0.900 |

The dataset is small, synthetic and written in clean English. The scores show that the release
process works. They do not predict accuracy on real customer tickets.
