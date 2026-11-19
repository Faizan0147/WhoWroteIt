"""Checks that the 21 features are computed exactly as in the old project."""

import numpy as np
import pandas as pd
import pytest

from src import config
from src.build_features import extract_features_frame, extract_numeric_features


def test_four_original_features_match_old_stored_values():
    """The old training file stores the 4 original features it computed."""
    old = pd.read_csv(config.OLD_TRAIN)
    feats = extract_features_frame(old["function_code"], n_jobs=1)
    for column in config.ORIGINAL_FEATURES:
        assert np.allclose(feats[column], old[column]), column


def test_21_features_in_fixed_order():
    features = extract_numeric_features("def f(x):\n    return x\n")
    assert list(features) == config.NUMERIC_FEATURES
    assert len(features) == 21


def test_invalid_code_is_rejected():
    with pytest.raises(ValueError):
        extract_numeric_features("def broken(:")
