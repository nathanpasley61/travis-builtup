"""Contract tests: the declared constants are internally consistent."""

import numpy as np

from travis_builtup import contract


def test_nodata_cannot_be_a_real_ndbi_value():
    assert not (-1.0 <= contract.NODATA <= 1.0)


def test_nodata_is_exactly_representable_in_value_dtype():
    assert contract.VALUE_DTYPE(contract.NODATA) == contract.NODATA


def test_scl_class_2_is_kept():
    assert 2 not in contract.SCL_MASK_CLASSES


def test_scl_mask_classes_are_valid_codes():
    assert contract.SCL_MASK_CLASSES <= set(range(12))


def test_dtypes():
    assert contract.VALUE_DTYPE is np.float32
    assert contract.FLAG_DTYPE is np.uint8
