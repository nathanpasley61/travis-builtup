"""The output contract: values every product must satisfy (DESIGN.md §6, §7.5).

These are defined in one place so the pipeline and the tests read the same numbers.
"""

import numpy as np

CRS = "EPSG:32614"  # UTM zone 14N, native to the Sentinel-2 tiles over Travis County
RESOLUTION_M = 20  # B11 (SWIR1) and B8A (narrow NIR) are both native 20 m
START_DATE = "2017-01-01"

VALUE_DTYPE = np.float32  # NDBI and fit outputs
FLAG_DTYPE = np.uint8  # quality and fill flags

# NDBI is bounded to [-1, 1], so any value outside that range can never be mistaken
# for a real measurement.
NODATA = np.float32(-9999.0)

# SCL classes removed before analysis (DESIGN.md §4). Class 2 is deliberately kept.
SCL_MASK_CLASSES = frozenset({0, 1, 3, 8, 9, 10, 11})

# Minimum data before a pixel gets a trend (DESIGN.md §5).
MIN_CLEAR_OBS = 30
MIN_YEARS = 6
MAX_GAP_DAYS = 365
