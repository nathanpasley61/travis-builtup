# DESIGN.md: Austin Built-Up Change from Sentinel-2

Status: draft outline. Decisions marked **Decided** are settled. Items marked **Open** still need a decision, with the options listed.

## 1. Question

How is the built-up index (NDBI) changing across Austin, Texas, from 2017 to the present? For every pixel the pipeline reports:

- **Rate:** the fitted change in NDBI per year.
- **Direction:** the sign of that change (built-up increasing, decreasing, or no significant trend).

Austin is a good test area because it is developing quickly on all sides. That gives the pipeline plenty of real change to detect, alongside stable areas that act as controls.

## 2. Data

| Item | Decision | Status |
|---|---|---|
| Sensor | Sentinel-2 L2A (surface reflectance) | Decided |
| Time span | 2017 to present (when both satellites are operating, with about a 5-day revisit) | Decided |
| Source | Earth Search STAC, Collection 1 (`sentinel-2-c1-l2a`), which is reprocessed to one consistent processing baseline. Verify the collection ID and its coverage before building. | Decided, pending verification |
| Area of interest | Travis County, Texas, using the U.S. Census TIGER/Line county boundary | Decided |
| Projection | UTM zone 14N (EPSG:32614), the native projection of the Sentinel-2 tiles over Austin | Decided |

**Rejected alternatives**
- *Landsat Collection 2, 2000 to present:* longer record, but it needs three sensors matched to each other, and Landsat 7 has striping gaps after 2003. It is also too close to my USGS work.
- *HLS (Harmonized Landsat Sentinel-2), 2013 to present:* already harmonized, but at 30 m it loses spatial detail.

## 3. Index

**Decided:** NDBI = (SWIR1 − NIR) / (SWIR1 + NIR)

**Decided: B11 (SWIR1) with B8A (narrow NIR), both native 20 m.** Output is on a 20 m grid. No resampling.
- Rejected: B11 resampled to 10 m and paired with B08. That implies spatial detail the SWIR band never measured.

**Known limitation:** NDBI confuses bare soil with built surfaces, so construction sites read as built-up before anything is built on them. Document this, and check how much it matters in the Giga Texas test (§7.4).

## 4. Processing

**Decided: mask clouds, then fit every clear observation (Option B).** No compositing or gap filling inside the analysis.

1. **Search:** query STAC for every scene over the area of interest in the time span. Travis County spans more than one Sentinel-2 tile, so overlapping tiles can deliver the same acquisition twice. Deduplicate to one observation per pixel per acquisition.
2. **Mask (Decided):** drop a pixel if **either** mask flags it.
   - **SCL (Sen2Cor scene classification, 20 m).** Mask: 0 no data, 1 saturated or defective, 3 cloud shadow, 8 cloud medium probability, 9 cloud high probability, 10 thin cirrus, 11 snow or ice. Keep: 4 vegetation, 5 not vegetated, 6 water, 7 unclassified.
   - **Class 2 (Decided: keep):** "dark features/shadows" before 2022-01-25, "topographic cast shadows" after. The earlier version can catch dark roofs and asphalt, so masking it would bias the built-up signal. Report how often class 2 occurs over built areas.
   - **ML mask: OmniCloudMask.** It runs on L2A directly (s2cloudless needs L1C) and detects thin cloud and cloud shadow.
   - **Dilation:** buffer the combined mask by a few pixels to catch cloud edges. Tune the buffer size.
3. **Index:** compute NDBI for each clear observation.
4. **Store:** write the irregular per-pixel time series to a Zarr cube, with dimensions (time, y, x).
5. **Fit:** for each pixel, fit a model to all of its clear observations (§5).
6. **Outputs:** maps of rate, sign, significance and fit quality, plus the number of clear observations per pixel.

**Display product (optional, separate):** monthly median composites for visualization only. Filled values carry a flag layer. They are never used in the trend analysis.

**Rejected alternatives**
- *Monthly composites with a trend fit on top:* throws away observations, and filled months are partly made up.
- *Annual composites:* loses too much information.

## 5. Trend model

**Decided:** per-pixel harmonic regression, which is a linear trend plus a seasonal curve, fit to irregularly spaced observations. t is in decimal years.

NDBI(t) = a + b·t + Σₖ [cₖ·cos(2πkt) + dₖ·sin(2πkt)] + ε

- **b** is the rate (NDBI per year).
- The sign of **b**, if significant, is the direction.

**Harmonics (Decided):** start with k = 2 (annual plus semiannual). Test k = 1, 2 and 3 with time-blocked cross-validation (§7.2), holding out whole years rather than random dates, and choose by prediction error and BIC.

**Significance (proposed):**
- Test the slope b with HAC (Newey-West) standard errors. Plain least-squares p-values assume independent residuals, and remote sensing residuals are autocorrelated, so plain p-values come out too small.
- Control the false discovery rate across all pixels (Benjamini-Hochberg). Without it, about 5% of stable pixels would test as "significant" by chance.
- Report a trend only if it is statistically significant **and** |b| exceeds a minimum effect size, chosen from the stable control sites.
- Rejected: seasonal Mann-Kendall, which expects regular seasonal sampling, not irregular observations.

**Minimum data per pixel (Decided; check with §7.2):**
- At least 30 clear observations.
- Clear observations in at least 6 separate years.
- No gap longer than 12 months.
- Pixels that fail get a "insufficient data" flag, not a trend.

**Breakpoints (Decided: full detection in this version).** Construction is a step change, and a single straight line smears a step into a slope. The model is therefore segmented: each pixel's record is split at detected breaks, and each segment gets its own harmonic regression (trend + seasons).

Per-pixel outputs:
- Number of breaks, plus the date and magnitude (jump in NDBI) of each break.
- Slope (rate) and sign (direction) for each segment, with significance as above.
- Overall net change from 2017 to the present.

**Detection method (Decided): a CCDC-style detector written for this project, in Python first.**
- Fit a segment, then declare a break when several consecutive new observations fall far outside its prediction.
- The detector's inner loop is the first candidate for the later C++ kernel (§6), verified against the Python version.
- Cross-checked on sample pixels against an existing implementation (BFAST or pyccd) (§7.3).
- **Parameters (Open, tune with §7.2):** how many consecutive outliers confirm a break, how far outside the prediction counts as an outlier, and the minimum segment length.
- Rejected: relying on an existing package as the main detector. They are built around multiple Landsat bands, and adapting them to a single index would hide the method instead of demonstrating it.

## 6. Engineering

| Item | Decision | Status |
|---|---|---|
| Orchestration | Dagster assets | Decided |
| Packaging | Docker image with a pinned lock file | Decided |
| CI | GitHub Actions runs the test suite on every push | Decided |
| Chunking | Two layouts. Ingest writes per scene (short in time, wide in space), then a rechunk step converts to long-in-time, small-in-space chunks (for example all dates × 256 × 256 pixels) for the per-pixel fit. | Decided |
| Data types | float32 for NDBI and fit outputs; uint8 for flags | Decided |
| Nodata | A value NDBI can never take (outside [−1, 1]), declared in the metadata | Decided |
| Later | The break detector's inner loop in C++ via pybind11, verified against the Python version; a small LLM evaluation harness | Planned |

## 7. Testing

### 7.1 Unit tests
- NDBI matches hand-calculated values.
- Divide by zero returns nodata.
- Nodata inputs stay nodata.
- Output stays within [−1, 1].
- Cloud mask on a synthetic SCL array keeps only the clear pixels.
- The combined mask removes a pixel when either SCL or OmniCloudMask flags it, and dilation grows the mask by the configured number of pixels.
- The minimum-data rule flags pixels with too few observations, too few years, or a long gap.
- Harmonic design matrix is built correctly for irregular dates.

### 7.2 Synthetic truth tests
- **Trend recovery:** a planted slope, seasonal curve and noise come back within a set tolerance.
- **No false trends:** a flat series with seasons and noise shows no significant trend.
- **False discovery rate:** across many simulated flat pixels, the share flagged as significant stays at or below the target rate. Repeat with autocorrelated noise to confirm the HAC correction works.
- **Sign:** planted positive and negative slopes come back with the correct sign.
- **Break recovery:** a planted step (for example, +0.2 NDBI in June 2021) is detected, with its date within a set tolerance and its magnitude within a set tolerance.
- **No false breaks:** series with seasons and noise but no step produce breaks at no more than a set rate.
- **Two breaks:** two planted steps in one series are both found and correctly ordered.
- **Break near the edge:** a step close to the start or end of the record is handled as the method documents (detected, or reported as unconfirmed).
- **Holdout (cross-validation):** hide real clear observations, fit without them, and report the prediction error. This is also used to choose k (§5).
- **Irregular sampling:** the model still recovers a planted trend when observations are sparse and clustered, as they are in cloudy seasons.

### 7.3 Independent cross-checks
- NDBI for one scene, computed separately with rasterio/GDAL, matches the pipeline within floating-point tolerance.
- The trend fit for a few pixels matches an independent fit (statsmodels or a hand-written least squares).
- Break detection on sample pixels broadly agrees with an existing implementation (BFAST or pyccd). Explain the disagreements.
- Built-up areas broadly agree with ESA WorldCover or Dynamic World. Investigate where they don't.

### 7.4 Known real-world events
Predictions are written down **before** results are viewed.
- **Giga Texas** (polygon to be defined): breaks detected around 2020–2022, with a positive jump in NDBI. Check whether the first break is site clearing (bare soil) and a later one is building (§3).
- **A new subdivision** (to be chosen): positive trend after its known build date.
- **Stable controls** (an established downtown block and a protected preserve, both to be chosen): no significant trend.
- **January 2022 processing change:** no area-wide jump in NDBI. This confirms the Collection 1 processing is consistent.

### 7.5 Data contract tests
- CRS is EPSG:32614.
- Grid resolution and alignment are fixed.
- Data types and the nodata value match what is declared.
- Time coordinates are sorted, with no duplicates, including after merging overlapping tiles.
- Every output pixel lies within the Travis County boundary.
- Metadata records the source collection, processing baseline, code version and run date.

### 7.6 Reproducibility tests
- The same inputs and environment produce bit-identical outputs (checksum comparison).
- An interrupted and resumed run equals an uninterrupted run.
- Across library upgrades, results agree within a documented tolerance.

## 8. Decision log

| Date | Decision | Why | Rejected |
|---|---|---|---|
| 2026-12-29 | Sentinel-2 only, 2017 to present | Clean 10–20 m data with a consistent sensor | Landsat 2000+ and HLS |
| 2026-12-29 | Fit the trend on every clear observation | Uses all the information, with no invented values | Monthly or annual composites |
| 2026-12-29 | Direction means the sign of the trend | Simple and testable | Compass direction of growth |
| 2026-12-29 | NDBI | Standard built-up index | BU index (NDBI − NDVI) |
| 2026-12-29 | B11 + B8A at native 20 m | No resampling | B11 resampled to 10 m with B08 |
| 2026-12-29 | Union of SCL and OmniCloudMask, dilated | ML mask catches thin cloud and shadow that SCL misses; works on L2A | SCL only; s2cloudless (needs L1C) |
| 2026-12-29 | Keep SCL class 2 | Pre-2022 "dark features" can be dark roofs and asphalt | Masking class 2 |
| 2026-12-29 | k = 2 to start, test 1–3 by year-blocked cross-validation | Fits seasonal shape without chasing noise | Fixed k chosen without testing |
| 2026-12-29 | Minimum 30 clear obs, 6 years, no gap over 12 months | Spread over time matters as much as count | Count-only threshold |
| 2026-12-29 | Full breakpoint detection now | Construction is a step change | Linear trend first, breaks later |
| 2026-12-29 | Write the CCDC-style detector in Python; C++ later | Shows the method is understood; clear C++ target | Existing package as the main detector |
| 2026-12-29 | Travis County | Clean, official boundary | City limits; metro area |
| 2026-12-29 | Display product built last | Keeps the analysis free of filled values | |
| 2026-12-29 | Rechunk to long-in-time chunks for fitting | Matches the per-pixel access pattern | One chunk layout for everything |
| 2026-12-29 | float32 for values, uint8 for flags | Enough precision at modest size | float64 |
