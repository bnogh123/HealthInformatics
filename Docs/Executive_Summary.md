# Executive Summary

## Business context and problem

A corporate wellness program wants to know whether its fitness-tracker participants are actually engaged, and where a small budget for challenges, nudges and coaching will do the most good. The raw device exports cannot answer that directly: they are spread over 17 differently-shaped files, about 15 million rows, with duplicates, missing data and days when the tracker was never worn.

**Problem statement:** turn two months of Fitbit exports from 35 participants into a trustworthy, queryable platform that shows who is engaged, when activity happens, and what the data does and does not support, so the program manager can decide where to spend the wellness budget.

**Scope:** ingestion, cleaning and profiling of the public Kaggle Fitbit dataset (12 Mar to 12 May 2016); a relational store (Cloud SQL, MySQL); a Medallion lakehouse (Databricks Bronze, Silver, Gold); and an interactive Streamlit dashboard for the program manager. Out of scope: real-time data, individual health advice, and any claim beyond this small sample.

## Stakeholders and decisions

| Stakeholder | Decision the platform supports |
|---|---|
| Wellness-program manager (primary client) | Which participants need outreach, and on which days and hours to schedule challenges |
| Program coaches | Which participants to contact about device usage versus motivation |
| Data and IT owner | Whether the device data is reliable enough to be a program KPI |

## Business questions and answers

| # | Question | Answer from the Gold layer (35 participants) |
|---|---|---|
| 1 | Who is engaged and who is not? | 9 participants are high activity (about 11,970 steps a day), 17 moderate (7,150), 3 low activity (3,690) and 6 are "low wear" (device not worn on 25% or more of days, 41% non-wear on average). |
| 2 | Is activity trending up or down for each person? | Per-person 7-day trends and week-over-week change are on the dashboard. Across 189 person-weeks, 52% saw a week-over-week decrease (median change -0.9%), so there is no overall trend, only individual ones. |
| 3 | Which days and hours should challenges and nudges target? | Sunday is the least active day (7,371 steps on average) and Saturday the most (8,523). Weekday activity peaks at 18:00 (about 598 steps in the hour), weekend activity at 14:00 (about 601). Early morning is weak: 07:00 on weekdays averages 322 steps. |
| 4 | Does a poor night's sleep reduce next-day activity? | No evidence of it. After under 6 hours of sleep, next-day steps averaged 9,326; after 6-7 hours 9,166; after 7-8 hours 9,084; only after 8 or more hours were they lower, at 7,122 (98 nights). |
| 5 | Is weight changing for those who log it? | Only 13 of 35 participants logged weight and 6 of them once. Among the 7 who logged repeatedly, the average change was +0.3 kg (range -1.5 to +3.9). |

## Data-grounded recommendations

1. **Fix device wear before running motivation campaigns.** Six of 35 participants (17%) did not wear the tracker on 25% or more of days, and across all participants 8.9% of participant-days (122 of 1,373) are non-wear. Their step counts understate their activity, so a "low activity" label for them mostly means "not wearing the device". Contact them about the device first.
2. **Run weekend-recovery challenges on Sundays.** Sunday is the weakest day by about 1,150 steps against Saturday. A Sunday-targeted challenge addresses the biggest gap in the weekly pattern.
3. **Time nudges for when people are already moving.** Weekday activity builds towards 18:00, with lunchtime and early evening strong and early morning weak. Nudges sent in the late afternoon reinforce an existing habit; morning nudges meet the weakest window.
4. **Do not launch a "sleep more to move more" message on this evidence.** Short sleep was not followed by lower activity, and the group with the longest sleep moved the least the next day, which may reflect rest days, weekends or unworn devices. With 70 to 98 nights per group and only 24 participants with sleep logs, this is a hint to study further, not a basis for a campaign.
5. **Do not use weight as a program KPI yet.** On average 77% of a participant's weigh-ins were entered manually, and only 13 participants logged any weight. Integrating a smart scale would be needed first.
6. **Treat heart-rate insights as a pilot.** Only 15 of 35 participants have heart-rate data.

## Value of the platform

- **One trusted source:** raw exports become a validated relational model (19 of 20 automated checks pass; the one warning is a 24-row disagreement between two source files) and a Gold layer in which each business question maps to one small table.
- **Cheap to run:** the dashboard reads pre-aggregated Gold tables, so the warehouse only does small queries, and every paid resource (Cloud SQL, the SQL warehouse) can be stopped when idle.
- **Reproducible:** one command per stage, Docker packaging, and an offline dashboard mode built from committed sample data.

## Limitations

35 participants over two months in 2016, a crowd-sourced sample with uneven device use. Results are descriptive, not causal, and should not be generalised to a wider workforce without a larger and more representative sample.
