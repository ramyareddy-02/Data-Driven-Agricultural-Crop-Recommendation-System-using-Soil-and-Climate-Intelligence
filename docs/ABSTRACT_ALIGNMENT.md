# Alignment with the approved abstract

## Problem statement

Farmers in Telangana choose crops under varying soil, rainfall and terrain. A choice that ignores soil nutrients,
climate or drainage can waste inputs and water. General advice often gives one answer, with no alternatives and no
explanation of field precautions.

## Objectives

1. Recommend three crops from soil and climate measurements, using machine learning.
2. Compare Decision Tree, Random Forest and Support Vector Machine fairly.
3. Give different, sourced precautions for plains and plateau land.
4. Explain each result and state its limits honestly.

## Requirement by requirement

| Approved requirement | Status | Where |
|---|---|---|
| N, P, K and soil pH | Done | Recommendation form, `RecommendRequest` |
| Temperature, humidity, rainfall | Done | Same |
| Plains and plateau classification | Done, chosen by the user | Landscape field |
| Different recommendations for each landscape | Done as **guidance**. The crop ranking does not change. | `PLN` and `PLT` rules |
| Random Forest, Decision Tree, SVM | Done, with a baseline | `ml/train.py`, Model laboratory |
| 2-3 crops instead of one | Done, always three | `Recommender.recommend` |
| Irrigation, soil conservation, drainage precautions | Done | Rules with sources |
| Fertiliser precautions | Partly done: advises a soil test, gives no doses | Rule `FER-01` |
| Easy interface | Done | Seven-page dashboard |

**Why landscape does not change the ranking.** The dataset has no landscape or region column. We found no source that
would justify a numerical adjustment to the model's probabilities. Changing the order without evidence would present an
invented number as a result. The precautions differ instead, and each one can be checked.

**Why there are no fertiliser doses.** The dataset does not state the unit of its N, P and K values. A dose needs a
laboratory soil test, the crop variety and local recommendations.

## Existing and proposed systems

| Typical existing approach | This project |
|---|---|
| One predicted crop | Three ranked crops, with weak ones labelled |
| Accuracy quoted without context | Baseline, cross-validation, test scores and reasons for high scores |
| Answers any input | Refuses unsupported values and warns about unusual ones |
| Regional claims from data without regions | Regional rules kept separate and cited |
| No explanation | Input effects, stability test and comparison with training data |

## Advantages

- Works offline on an ordinary laptop, without paid services.
- Every score and every rule can be traced to a file or a source.
- Rules can be updated without retraining the model.

## Limitations

See [DATA_LIMITATIONS.md](DATA_LIMITATIONS.md). In short, the training data is constructed, and the system has not been
tested on real farms or reviewed by an agronomist.

## Future scope (not implemented)

| Idea | What it needs first |
|---|---|
| Train on real Telangana fields | Measured soil, location, season and yield for each field |
| Landscape-aware ranking | Field data with landscape labels |
| Fertiliser doses | Soil tests with known units and state recommendations |
| Live or historical weather for a location | A defined rainfall period in the training data, so that values can be compared |
| District map | Boundary data with a clear licence |
| Telugu interface | Translation reviewed by a fluent speaker with farming knowledge |
| Yield prediction | Field-level yield data. The Kaggle yield file is state-level only |
