# Viva preparation

Exact scores are in [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

**1. What does the system do, in one sentence?**
It ranks three crops from seven soil and climate values with a trained classifier, and adds sourced precautions for the
user's zone and landscape.

**2. Which algorithms did you compare, and why these?**
A Decision Tree, because it is easy to interpret. A Random Forest, because averaging many trees reduces the overfitting of
one tree. A Support Vector Machine, because it finds wide-margin boundaries and works on a different principle. A
DummyClassifier shows what no learning would score.

**3. How does a Random Forest work?**
Each tree is trained on a bootstrap sample of the rows, and each split considers a random subset of the inputs. The trees
therefore make different errors. The forest averages their class probabilities.

**4. Why was Random Forest selected?**
We fixed the rule in advance: keep models within one standard error of the best cross-validated macro-F1, then take the
lowest log loss. Only Random Forest met the first condition (macro-F1 0.994), and it also had the lowest log loss (0.060).

**5. Is Random Forest really better than SVM here?**
By our rule, yes, but the gap is small: 3 test errors against 5 in 440 rows. That difference alone is too small to claim a
general advantage.

**6. How did you prevent data leakage?**
The test set was separated first. All tuning used cross-validation inside the training rows. The scaler is inside the
pipeline, so each fold learns its scaling from its own training part. The test rows were scored after selection.

**7. Why does the SVM need scaling but the trees do not?**
An SVM depends on distances and dot products, so a wide-range input would dominate. A tree compares one input with a
threshold at a time, so scale does not matter.

**8. Your accuracy is above 99%. Is the model overfitted?**
Cross-validation and test scores agree, so it is not overfitted to the training rows. The reason is an easy dataset:
crops have narrow, separate ranges. The score is valid for this dataset and does not carry over to real farms.

**9. Why use macro-F1 as well as accuracy?**
Macro-F1 gives each crop equal weight and combines precision with recall. With balanced classes the two are close here,
but macro-F1 would expose a crop that is always missed.

**10. What does log loss measure?**
It measures the quality of the probabilities. It punishes confident wrong answers heavily. We show probabilities to
users, so it matters. The Decision Tree has good accuracy but poor log loss, because its probabilities are close to 0 or 1.

**11. What does "Rice 95%" mean?**
The forest's averaged class probability for rice is 0.95. It is not a 95% chance of a good harvest.

**12. Are the probabilities calibrated?**
We tested sigmoid calibration by cross-validation. It raised the log loss from 0.060 to 0.099, so we did not use it. The
expected calibration error on the test set is 0.040. We cannot say how well calibrated it would be on real fields.

**13. Did the model learn about Telangana?**
No. The data has no location column. Regional guidance comes from separate rules based on published sources.

**14. Then what changes between plains and plateau?**
The precautions. Plains rules cover drainage and waterlogging. Plateau rules cover contour bunding, runoff, moisture
conservation and stored water. The crop ranking stays the same, and a test confirms it.

**15. Is an agro-climatic zone the same as a landscape?**
No. A zone groups districts by rainfall, soil and temperature. Plains or plateau describes the terrain of a field. A
district tells us the zone, but the user must state the landscape.

**16. How do you explain an individual prediction?**
We replace one input at a time with the training median and report the change in probability. We also compare the input
with the training range of each crop. This shows the model's behaviour, not cause and effect.

**17. What is permutation importance, and what did it show?**
It is the drop in score when one column is shuffled. Humidity had the largest drop, then nitrogen and rainfall. pH and
temperature had little effect. That is a property of this dataset. It does not mean pH is unimportant to crops.

**18. What if a user enters a value the model has never seen?**
Slightly outside the training range gives a warning. Far outside gives a refusal. We also measure the distance to the
nearest training row, to catch strange combinations of normal values.

**19. Why does annual rainfall of 900 mm get refused?**
The training values run from about 20 to 299 mm, and the publisher does not state the period. An annual total is a
different quantity, so any answer would be meaningless.

**20. Why did you not add the yield dataset to the training data?**
Its rows describe a state, a crop and a year. Our training rows describe one soil and climate sample. There is no common
key, so a join would invent relationships.

**21. How is the model served?**
It is loaded once when FastAPI starts, after its SHA-256 and scikit-learn version are checked. It is never trained during a
request.

**22. How would you improve the system?**
Collect real field records from Telangana with laboratory units, location, season and yield, then retrain and validate by
location. After that, ask agronomists to review the rules.
