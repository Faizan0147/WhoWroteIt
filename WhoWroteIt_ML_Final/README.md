# WhoWroteIt - Machine Learning Module

## Overview
Classifies Python code as Human-written (0) or AI-generated (1).

## Dataset
- Total samples: 2670
- Human samples: 1964
- AI-generated samples: 706
- Deduplicated training samples: 1818

## Features
- 4 selected original numerical features
- 17 advanced numerical features
- Character-level TF-IDF features

## Models Compared
- Logistic Regression
- Random Forest
- Gradient Boosting
- TF-IDF with Logistic Regression

## Final Model
Balanced Logistic Regression with character-level TF-IDF and 21 numerical features.

## Grouped Validation Results
| Metric | Result |
|---|---:|
| Accuracy | 72.83% |
| Balanced Accuracy | 70.94% |
| AI Precision | 47.55% |
| AI Recall | 67.10% |
| AI F1-score | 55.66% |
| ROC-AUC | 79.09% |

These are grouped cross-validation results, not an untouched independent benchmark.

## Project Contribution
Dataset preparation, deduplication, feature engineering, model comparison, hyperparameter tuning, threshold optimization, error analysis, final model selection, and prediction implementation.
