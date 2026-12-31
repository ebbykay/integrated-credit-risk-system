# Defence speaking notes — results segment

Allow around five minutes for this segment within the presentation.

**What I tested.** “My project asks two related questions. How likely is a loan to be charged off? And when a lender has limited money, which combination of loans should it fund? I studied 589,249 individual LendingClub loans with a common 36-month term. I kept the 2015 loans for the final evaluation.”

**What the models showed.** “I compared Logistic Regression, Decision Tree, Random Forest and XGBoost. XGBoost gave the most accurate probabilities on validation, narrowly ahead of Random Forest. All four relied most on the borrower’s credit score at origination. Its main weakness emerged in the test year. It predicted about 13 charge-offs per 100 loans on average, while the records showed nearly 15. That matters because the optimiser uses those probabilities to estimate how much money the lender might lose.”

**What the optimiser added.** “I then gave the system 1,000 candidate loans per month and set limits on capital and expected loss. Across twelve months, it selected 2,934 loans under the base assumptions. The estimated net value was about 82,000 US dollars higher than taking loans in order of their individual expected value. Tightening the loss limit reduced the number funded to 2,329. When I switched from XGBoost to Random Forest and kept the lending rules fixed, the two models agreed on funding 2,470 loans. The dollar gains are model estimates.”

**What I found when I checked the optimiser.** “I then checked what happened to the selected loans. The model expected about 12 in every 100 to be charged off, and nearly 19 were. The optimiser estimated a gain of 2.16 million dollars. Under my cost assumption, the loans actually lost about 270,000. An optimiser looks for loans that seem safe and pay well, so it also finds the loans where the model is wrong. I consider this the main lesson of the project.”

**Why it happened.** “I tested one explanation. LendingClub charged more for risks my model could not see. When I added the interest rate, the gap roughly halved, but it did not close. I also found that many borrowers repaid early, which cost almost as much expected income as the extra defaults.”

**A surprising result.** “I assumed that a failed loan loses 60 per cent. The records showed about 36. When I used the measured figure, the optimiser did worse, and the loss roughly doubled. The high assumption had been hiding the model's mistakes. This taught me that the risk estimates must be fixed first.”

**How I corrected it.** “I added the interest rate and adjusted the risk estimates using the loans selected in the previous six months. In 2015 the gap between predicted and actual charge-offs closed. The portfolio moved from a loss of about 270,000 dollars to a gain of about 65,000, which is roughly break-even. There is an important limit. The adjustment used outcomes that a lender in January 2015 would not have known. So it shows where the problem was, and it is not yet a method a lender could use.”

**What optimisation added.** “With corrected risk estimates, the optimiser and two simple rankings gave the same result. In this study, good risk estimates mattered more than a sophisticated optimiser.”

**What the time series analysis showed.** “I rebuilt a monthly record of first missed payments and tested forecasts three months ahead. I fixed the rules before looking at the forecasts. My model did not beat a simple method based on the age of each loan, so I report it as unsuccessful. I also found that most training outcomes would not have been known by the start of 2015.”

**What this means for Ghana.** “My experience in Ghana motivated the lending problem. The empirical results come from US data. A Ghanaian lender would need to test the model with its own records before relying on its risk estimates.”

[Chapter Four draft and evidence](CHAPTER_FOUR.md)
