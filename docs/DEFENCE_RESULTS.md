# Defence speaking notes — results segment

Allow around two and a half minutes for this segment within the presentation.

**What I tested.** “My project asks two related questions. How likely is a loan to be charged off? And when a lender has limited money, which combination of loans should it fund? I studied 589,249 individual LendingClub loans with a common 36-month term. I kept the 2015 loans for the final evaluation.”

**What the models showed.** “I compared Logistic Regression, Decision Tree, Random Forest and XGBoost. XGBoost gave the most accurate probabilities on validation, narrowly ahead of Random Forest. All four relied most on the borrower’s credit score at origination. Its main weakness emerged in the test year. It predicted about 13 charge-offs per 100 loans on average, while the records showed nearly 15. That matters because the optimiser uses those probabilities to estimate how much money the lender might lose.”

**What the optimiser added.** “I then gave the system 1,000 candidate loans per month and set limits on capital and expected loss. Across twelve months, it selected 2,934 loans under the base assumptions. The estimated net value was about 82,000 US dollars higher than taking loans in order of their individual expected value. Tightening the loss limit reduced the number funded to 2,329. When I switched from XGBoost to Random Forest and kept the lending rules fixed, the two models agreed on funding 2,470 loans. The dollar gains are model estimates.”

**What I found when I checked the optimiser.** “I then asked whether the selected loans behaved as predicted. They did not. The model expected about 12 in every 100 to be charged off, and nearly 19 were. At that rate, most of the estimated profit disappears. An optimiser looks for loans that seem safe and pay well, so it also finds the loans where the model is wrong. A model can look reliable overall and still mislead the decision it feeds. I consider this one of the main lessons of the project.”

**Why forecasting stayed conditional.** “I could identify the month each loan was issued and its eventual outcome. I could therefore compare groups of loans issued in different years. To test a historical forecast fairly, I would also need to establish which outcomes the lender knew at each forecast date. That timing remains unverified, so I report the historical patterns.”

**What this means for Ghana.** “My experience in Ghana motivated the lending problem. The empirical results come from US data. A Ghanaian lender would need to test the model with its own records before relying on its risk estimates.”

[Chapter Four draft and evidence](CHAPTER_FOUR.md)
