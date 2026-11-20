# Final recommendation: use the NEW model, with three caveats

Numbers below come from `reports/comparison_old_vs_new.csv` and
`reports/evaluation_results.csv`, produced by `python run_pipeline.py`.
Both models use the same recipe (21 features + character TF-IDF + balanced
Logistic Regression); only their training data differs.

| Metric (own test set) | Old model | New model |
|---|---:|---:|
| Test samples | 485 | 164,007 |
| Threshold | 0.52 | 0.33 |
| Accuracy | 0.7732 | 0.9418 |
| Balanced accuracy | 0.7272 | 0.9185 |
| AI precision / recall / F1 | 0.5141 / 0.6404 / 0.5703 | 0.9556 / 0.9665 / 0.9610 |
| Human precision / recall / F1 | 0.8805 / 0.8140 / 0.8459 | 0.9000 / 0.8705 / 0.8850 |
| ROC-AUC | 0.7951 | 0.9818 |
| Human code called AI (false-positive rate) | 18.6 % | 13.0 % |
| AI code missed (false-negative rate) | 36.0 % | 3.4 % |

## Why the new model is better

* It is better on every metric above.
* It stays better when the comparison is made fair for class balance. The
  new test set is 74 % AI and the old one 23.5 %. Re-applied to the old 23.5 %
  share, the new model's accuracy is 0.893, AI precision 0.696 and AI F1
  0.809, all still above the old model's 0.773 / 0.514 / 0.570.
* Its result is reliable. It is measured on 164,007 test samples that the
  model never saw, with no problem or code shared between train and test.
  The validation set gives almost the same result (balanced accuracy 0.9162
  vs 0.9185), so the 0.33 threshold holds on new data.
* The old result is weaker than it looks. Its test set has only 485 samples,
  and 91 of them also appear in its training data; without those rows its
  ROC-AUC drops from 0.795 to 0.757. The old project also used this test
  set to choose between models.

## Caveats

1. **It only works on code like its training data (GitHub functions).**
   On the old dataset's code it scores ROC-AUC 0.498, which is chance level.
   The old model is no better the other way round (ROC-AUC 0.320 on the new
   test set). Neither model is a general-purpose detector.
2. **About 1 in 8 human samples is flagged as AI** at threshold 0.33. The
   threshold was chosen to maximise AI F1, which favours catching AI. A
   higher threshold flags fewer humans and misses more AI; see
   `reports/threshold_search.csv`.
3. **The dataset has formatting quirks.** Human samples are often class
   methods with 8-space indentation, and AI samples often start with
   imports or docstrings. An earlier analysis showed that the model partly
   relies on these clues, so expect lower accuracy on everyday code.
