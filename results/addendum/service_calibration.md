# One calibration constant per service (exploratory)

Written by `scripts/service_calibration.py` from `addendum` (`scope`, `-C`); model from `main`. The method and the pass rules are in the script's header.

## Delta at each rate

Extra cycles per sample. A constant cost per sample gives the same Delta at every rate. *Model*: cycles per sample the model gives the service at 4,999 Hz, without the fixed cost of `-F`.

| Service | Groups | Delta at 99 Hz | Delta at 999 Hz | Delta at 4,999 Hz | Model |
|---|---|---|---|---|---|
| nginx | 10 | 13,772 [-57,839, 75,426] | 10,523 [3,883, 17,021] | 11,973 [10,290, 13,686] | 20,118 |
| redis | 10 | 53,630 [4,132, 111,781] | 14,888 [10,220, 21,743] | 6,704 [5,847, 7,703] | 21,153 |
| postgres | 10 | 178,366 [121,377, 234,788] | 31,565 [26,533, 37,289] | 15,986 [15,104, 16,894] | 13,663 |
| goapi | 10 | 74,034 [30,064, 114,313] | 22,940 [19,362, 27,138] | 11,882 [10,911, 12,841] | 12,979 |
| javaapi | 10 | 72,180 [-118,909, 258,687] | 11,820 [-1,194, 21,201] | 7,255 [4,485, 9,766] | 13,020 |

For scale: a synthetic program 4 frames deep costs 9,110 (warm handler) to 14,164 (cold) cycles per sample.

### Test 1: Delta calibrated at 999 Hz

**5 of 10 pass.** Mean absolute error 1.12 points; the model alone 1.47.

| Service | Hz | Measured loss | Model alone | Calibrated | Error (points) | Relative | Verdict |
|---|---|---|---|---|---|---|---|
| nginx | 99 | 0.44% | 0.37% | 0.42% | -0.02 [-0.28, +0.29] | -3% | pass |
| nginx | 4,999 | 7.93% | 5.07% | 7.59% | -0.35 [-1.63, +0.91] | -4% | pass |
| redis | 99 | 0.64% | 0.38% | 0.45% | -0.18 [-0.43, +0.04] | -29% | pass |
| redis | 4,999 | 6.92% | 5.32% | 8.87% | +1.95 [+0.86, +3.43] | +28% | **fail** |
| postgres | 99 | 1.19% | 0.34% | 0.49% | -0.69 [-0.95, -0.43] | -58% | **fail** |
| postgres | 4,999 | 7.35% | 3.53% | 11.07% | +3.72 [+2.65, +4.96] | +51% | **fail** |
| goapi | 99 | 0.70% | 0.35% | 0.45% | -0.24 [-0.43, -0.04] | -35% | pass |
| goapi | 4,999 | 6.21% | 3.37% | 8.85% | +2.64 [+1.88, +3.52] | +43% | **fail** |
| javaapi | 99 | 0.69% | 0.35% | 0.40% | -0.29 [-1.14, +0.57] | -41% | pass |
| javaapi | 4,999 | 5.11% | 3.38% | 6.20% | +1.09 [-1.35, +2.98] | +21% | **fail** |

### Test 2: Delta calibrated at 99 Hz

**2 of 10 pass.** Mean absolute error 9.50 points; the model alone 1.72.

| Service | Hz | Measured loss | Model alone | Calibrated | Error (points) | Relative | Verdict |
|---|---|---|---|---|---|---|---|
| nginx | 999 | 1.77% | 1.27% | 1.93% | +0.15 [-2.97, +2.83] | +9% | pass |
| nginx | 4,999 | 7.93% | 5.07% | 8.36% | +0.43 [-16.40, +14.95] | +5% | pass |
| redis | 999 | 2.07% | 1.36% | 3.91% | +1.85 [-0.38, +4.35] | +89% | **fail** |
| redis | 4,999 | 6.92% | 5.32% | 18.12% | +11.20 [-0.48, +24.87] | +162% | **fail** |
| postgres | 999 | 2.47% | 0.96% | 9.47% | +7.00 [+4.39, +9.55] | +284% | **fail** |
| postgres | 4,999 | 7.35% | 3.53% | 46.09% | +38.74 [+25.34, +52.03] | +527% | **fail** |
| goapi | 999 | 2.06% | 0.96% | 4.49% | +2.44 [+0.36, +4.35] | +119% | **fail** |
| goapi | 4,999 | 6.21% | 3.37% | 21.04% | +14.83 [+4.40, +24.34] | +239% | **fail** |
| javaapi | 999 | 1.54% | 0.97% | 4.41% | +2.88 [-5.79, +11.46] | +187% | **fail** |
| javaapi | 4,999 | 5.11% | 3.38% | 20.60% | +15.49 [-29.64, +59.78] | +303% | **fail** |

### Test 2: Delta calibrated at 4,999 Hz

**4 of 10 pass.** Mean absolute error 0.35 points; the model alone 0.62.

| Service | Hz | Measured loss | Model alone | Calibrated | Error (points) | Relative | Verdict |
|---|---|---|---|---|---|---|---|
| nginx | 99 | 0.44% | 0.37% | 0.43% | -0.01 [-0.30, +0.32] | -2% | pass |
| nginx | 999 | 1.77% | 1.27% | 1.84% | +0.07 [-0.18, +0.33] | +4% | pass |
| redis | 99 | 0.64% | 0.38% | 0.42% | -0.22 [-0.49, +0.01] | -35% | pass |
| redis | 999 | 2.07% | 1.36% | 1.67% | -0.39 [-0.69, -0.17] | -19% | **fail** |
| postgres | 99 | 1.19% | 0.34% | 0.42% | -0.77 [-1.03, -0.50] | -65% | **fail** |
| postgres | 999 | 2.47% | 0.96% | 1.72% | -0.74 [-0.99, -0.53] | -30% | **fail** |
| goapi | 99 | 0.70% | 0.35% | 0.40% | -0.29 [-0.48, -0.09] | -42% | pass |
| goapi | 999 | 2.06% | 0.96% | 1.53% | -0.53 [-0.70, -0.38] | -26% | **fail** |
| javaapi | 99 | 0.69% | 0.35% | 0.38% | -0.31 [-1.18, +0.59] | -45% | **fail** |
| javaapi | 999 | 1.54% | 0.97% | 1.32% | -0.22 [-0.60, +0.27] | -14% | **fail** |

### Test 3: one Delta for all, from the other four services

**6 of 15 pass.** Mean absolute error 0.52 points; the model alone 1.27.

| Service | Hz | Measured loss | Model alone | Calibrated | Error (points) | Relative | Verdict |
|---|---|---|---|---|---|---|---|
| nginx | 99 | 0.44% | 0.37% | 0.82% | +0.38 [+0.00, +0.80] | +87% | **fail** |
| nginx | 999 | 1.77% | 1.27% | 2.24% | +0.47 [+0.12, +0.83] | +26% | **fail** |
| nginx | 4,999 | 7.93% | 5.07% | 7.57% | -0.36 [-0.80, +0.07] | -5% | pass |
| redis | 99 | 0.64% | 0.38% | 0.78% | +0.15 [-0.22, +0.50] | +23% | pass |
| redis | 999 | 2.07% | 1.36% | 2.27% | +0.21 [-0.16, +0.50] | +10% | pass |
| redis | 4,999 | 6.92% | 5.32% | 8.13% | +1.21 [+0.89, +1.50] | +17% | **fail** |
| postgres | 99 | 1.19% | 0.34% | 0.60% | -0.59 [-0.96, -0.22] | -50% | **fail** |
| postgres | 999 | 2.47% | 0.96% | 1.68% | -0.79 [-1.13, -0.50] | -32% | **fail** |
| postgres | 4,999 | 7.35% | 3.53% | 5.79% | -1.56 [-1.86, -1.26] | -21% | **fail** |
| goapi | 99 | 0.70% | 0.35% | 0.72% | +0.03 [-0.29, +0.34] | +4% | pass |
| goapi | 999 | 2.06% | 0.96% | 1.78% | -0.27 [-0.55, -0.02] | -13% | **fail** |
| goapi | 4,999 | 6.21% | 3.37% | 5.87% | -0.33 [-0.64, -0.03] | -5% | pass |
| javaapi | 99 | 0.69% | 0.35% | 0.72% | +0.04 [-0.84, +0.94] | +5% | pass |
| javaapi | 999 | 1.54% | 0.97% | 1.93% | +0.39 [-0.09, +1.02] | +25% | **fail** |
| javaapi | 4,999 | 5.11% | 3.38% | 6.16% | +1.05 [+0.42, +1.74] | +20% | **fail** |

### Test 4: two constants per service (fixed loss and cost per sample), from the other two rates

**10 of 15 pass.** Mean absolute error 0.37 points; the model alone 1.27.

| Service | Hz | Measured loss | Model alone | Calibrated | Error (points) | Relative | Verdict |
|---|---|---|---|---|---|---|---|
| nginx | 99 | 0.44% | 0.37% | 0.35% | -0.09 [-0.24, +0.06] | -21% | pass |
| nginx | 999 | 1.77% | 1.27% | 1.85% | +0.08 [-0.05, +0.19] | +4% | pass |
| nginx | 4,999 | 7.93% | 5.07% | 7.52% | -0.41 [-1.06, +0.25] | -5% | pass |
| redis | 99 | 0.64% | 0.38% | 0.89% | +0.26 [-0.00, +0.47] | +40% | pass |
| redis | 999 | 2.07% | 1.36% | 1.86% | -0.21 [-0.38, +0.00] | -10% | **fail** |
| redis | 4,999 | 6.92% | 5.32% | 8.06% | +1.14 [-0.01, +2.07] | +16% | **fail** |
| postgres | 99 | 1.19% | 0.34% | 1.33% | +0.14 [-0.16, +0.47] | +12% | pass |
| postgres | 999 | 2.47% | 0.96% | 2.35% | -0.12 [-0.38, +0.13] | -5% | pass |
| postgres | 4,999 | 7.35% | 3.53% | 7.98% | +0.63 [-0.73, +2.07] | +9% | pass |
| goapi | 99 | 0.70% | 0.35% | 1.05% | +0.35 [+0.08, +0.62] | +51% | **fail** |
| goapi | 999 | 2.06% | 0.96% | 1.77% | -0.29 [-0.50, -0.06] | -14% | **fail** |
| goapi | 4,999 | 6.21% | 3.37% | 7.77% | +1.57 [+0.35, +2.74] | +25% | **fail** |
| javaapi | 99 | 0.69% | 0.35% | 0.65% | -0.04 [-0.61, +0.45] | -6% | pass |
| javaapi | 999 | 1.54% | 0.97% | 1.57% | +0.03 [-0.36, +0.50] | +2% | pass |
| javaapi | 4,999 | 5.11% | 3.38% | 4.93% | -0.18 [-2.70, +1.99] | -3% | pass |

### The two constants of test 4

From the gaps at 99 and 4,999 Hz.

| Service | Extra fixed loss (points) | Extra cycles per sample |
|---|---|---|
| nginx | 0.01 [-0.33, 0.30] | 11,936 [10,769, 13,529] |
| redis | 0.23 [-0.01, 0.50] | 5,756 [4,911, 6,652] |
| postgres | 0.78 [0.51, 1.05] | 12,705 [11,946, 13,409] |
| goapi | 0.30 [0.09, 0.49] | 10,627 [9,780, 11,373] |
| javaapi | 0.31 [-0.60, 1.21] | 5,944 [2,769, 8,573] |
