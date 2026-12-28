# Five-minute demonstration

## Before the session

1. Follow "Run it" in the [README](../README.md) once, while you have internet.
2. Start the server and open <http://127.0.0.1:8000>.
3. Optional: turn Wi-Fi off, to show that the system works offline.

## Script

**0:00 Overview.** "The system ranks three crops from seven measurements. A trained model does the ranking. Separate,
sourced rules add advice for Telangana." Point to the box on what it cannot tell you.

**0:40 Recommendation.** Click **Wet plains, Khammam**. Rice ranks first at about 95%. Say: "This is a classifier
probability, not a chance of a good harvest." Show the input effects, then the drainage guidance with its sources.

**1:30 Plateau.** Change **Landscape** to Plateau and click **Recommend crops**. Point out that the ranking is unchanged and
the guidance now covers contour bunding, furrows and farm ponds. Say: "Our data has no landscape column, so we do not
pretend the model learned it."

**2:10 Doubt and refusal.** Click **No clear winner**. The top crops are close, and a warning says the order is unstable.
Click **Refused: annual rainfall**. The system declines to answer and says why.

**2:50 Comparison.** Click **Dry plateau, Vikarabad**, then **Compare these crops**. Show your values against each crop's
training range, and the FAO requirements.

**3:20 Model laboratory.** Show the table of four models. "Random Forest won by a rule we fixed in advance." Switch the
confusion matrix to another model. Then read the warning about high scores, and show how accuracy falls with noise.

**4:10 Dataset.** Show the limitations, then choose `K` to see how separated the crops are. "This is why the scores are
high."

**4:35 Report.** Open **Report** and click **Print or save as PDF**.

**4:50 Close.** "The next step is real field data from Telangana, with known units and yields."

## If something goes wrong

| Problem | Fix |
|---|---|
| Page does not open | Check that the server window is still running |
| Port 8000 is in use | Add `--port 8010` to the start command and open that port |
| "Model artifact" error | Run `python -m ml.train` and `python -m ml.evaluate` in the virtual environment |
| Only the API works, no page | Run `npm --prefix frontend run build`, then restart the server |
