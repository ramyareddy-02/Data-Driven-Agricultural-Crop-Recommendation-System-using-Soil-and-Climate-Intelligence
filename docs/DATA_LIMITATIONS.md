# Data limitations

Measured facts below come from `ml/reports/dataset_summary.json`. Sources, licences and checksums are in
[../data/SOURCES.md](../data/SOURCES.md).

## What the training data is

2,200 rows, 22 crops, exactly 100 rows per crop, seven numerical inputs. There are no missing values, no duplicate rows
and no near-duplicates by our definition (a distance under 0.1 in standardised units). The Kaggle copy is byte-identical
to the file in this repository, so nothing was merged.

The publisher says it was built by augmenting rainfall, climate and fertiliser datasets for India. The method is not
described.

## What it does not tell us

| Gap | Consequence |
|---|---|
| N, P and K have no unit. The publisher calls them a "ratio". | Soil Health Card values in kg/ha cannot be entered with confidence. No fertiliser doses are given. |
| Rainfall has no time period. | Annual, monthly or daily rainfall cannot be matched to it. Weather services are not connected to the classifier. |
| No district, landscape, soil type or season. | The model cannot learn regional or seasonal effects. Regional guidance comes from rules. |
| No yield, price or outcome. | A probability is not a chance of success, a yield or a profit. |
| Only 22 crops. | Major Telangana crops such as turmeric, chilli, groundnut, soybean and jowar can never be suggested. |
| Balanced by construction. | It says nothing about how common or how suitable a crop is in Telangana. |

## Why accuracy is so high

Crops occupy narrow, separate ranges. For potassium, 99.6% of the variance lies between crops. For humidity it is 96.8%.
For 97.7% of rows, the single most similar other row is the same crop. A simple decision tree already reaches 98%, so
the task is easy, and a high score is not evidence that farm decisions would be right.

When random noise of half a standard deviation is added to every input, test accuracy falls from 99.3% to about 55%.
Real field measurements are not perfectly precise.

## Outliers

Some values are statistical outliers by the interquartile rule: 200 for potassium, 138 for phosphorus, 100 for rainfall,
86 for temperature, 57 for pH and 30 for humidity. They were kept. Many belong to whole crops with distinct needs, such as
grapes and apple, whose potassium values are far above the rest.

## Limits of the regional rules

- Zone data comes from a horticultural university, so its crop lists cover horticultural crops only.
- FAO EcoCrop gives broad global ranges, not values for Telangana varieties.
- FAO rates water-shortage sensitivity for 9 of our 22 crops. The others are shown as "not rated".
- Zone rainfall is a long-term average for a large area, not for one field.
- One waterlogging source is a 2011 contingency plan for a single district (Karimnagar).
- The rules were compiled from published documents by the project, not reviewed by an agronomist.

## Limits of the history charts

Yield covers 2013-2019 at state level. Rainfall covers 1901-2015 for one meteorological sub-division. Both are background
information. Neither is current, and neither is used by the model.
