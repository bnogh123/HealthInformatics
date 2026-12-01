-- =====================================================================
-- Fitbit (Kaggle arashnic/fitbit)  --  DML.sql  (MySQL 8.0)
-- Data Manipulation Script: loads the cleaned CSVs in ingested_data/ into the
-- schema built by DDL.sql, then runs validation, aggregation and window-function
-- queries.  RUN DDL.sql FIRST.
--
-- BEFORE RUNNING
--  1. Run Localized_Ingestion.py / Automated_Ingestion.py, then `EDA.py clean`.
--     Files must be named  s<session>_<name>.csv  (e.g. s1_dailyActivity_merged.csv).
--  2. Find/replace '/home/yoshi/Downloads/HealthInformatics-main/ingested_data' with the
--     absolute path of your own ingested_data folder (LOAD DATA needs a literal path).
--  3. LOCAL INFILE must be enabled on BOTH sides:
--       server :  SET GLOBAL local_infile = 1;          (needs admin rights)
--       Workbench: Manage Server Connections > your connection > Advanced >
--                  "Others" box:  OPT_LOCAL_INFILE=1    (then reconnect)
--  4. Extra trailing CSV columns (date_collected_start/end, session, session_id)
--     are ignored on purpose: session_id comes from the file prefix (s1_/s2_).
--  5. Line endings are assumed to be '\n' (Linux/macOS). On Windows change the
--     LINES TERMINATED BY clauses to '\r\n'.
--
-- Loads use IGNORE INTO so exact duplicate rows (e.g. minuteSleep) are skipped
-- instead of aborting on the primary key. Verify with the row counts in Part 2.
-- =====================================================================

USE fitbit;

SET @old_fk = @@foreign_key_checks;
SET @old_sql_mode = @@sql_mode;
SET SESSION sql_mode = REPLACE(@@sql_mode, 'NO_ZERO_DATE', '');

-- =====================================================================
-- PART 1: LOAD
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1a. Participant (parent of every FK) -- must be loaded first
-- ---------------------------------------------------------------------
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_dailyActivity_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(Id);

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_dailyActivity_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(Id);

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_sleepDay_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(Id);

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_weightLogInfo_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(Id);

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_weightLogInfo_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(Id);

-- ---------------------------------------------------------------------
-- 1b. Fact tables (CollectionSession rows 1 and 2 are seeded by DDL.sql)
--     session 1 = 2016-03-12..2016-04-12, session 2 = 2016-04-12..2016-05-12
-- ---------------------------------------------------------------------
-- DailyActivity
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_dailyActivity_merged.csv'
IGNORE INTO TABLE DailyActivity
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    TotalSteps,
    TotalDistance,
    TrackerDistance,
    LoggedActivitiesDistance,
    VeryActiveDistance,
    ModeratelyActiveDistance,
    LightActiveDistance,
    SedentaryActiveDistance,
    VeryActiveMinutes,
    FairlyActiveMinutes,
    LightlyActiveMinutes,
    SedentaryMinutes,
    Calories
)
SET
    ActivityDate = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_dailyActivity_merged.csv'
IGNORE INTO TABLE DailyActivity
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    TotalSteps,
    TotalDistance,
    TrackerDistance,
    LoggedActivitiesDistance,
    VeryActiveDistance,
    ModeratelyActiveDistance,
    LightActiveDistance,
    SedentaryActiveDistance,
    VeryActiveMinutes,
    FairlyActiveMinutes,
    LightlyActiveMinutes,
    SedentaryMinutes,
    Calories
)
SET
    ActivityDate = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 2;

-- DailyCalories
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_dailyCalories_merged.csv'
IGNORE INTO TABLE DailyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Calories
)
SET
    ActivityDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 2;

-- DailyIntensities
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_dailyIntensities_merged.csv'
IGNORE INTO TABLE DailyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    SedentaryMinutes,
    LightlyActiveMinutes,
    FairlyActiveMinutes,
    VeryActiveMinutes,
    SedentaryActiveDistance,
    LightActiveDistance,
    ModeratelyActiveDistance,
    VeryActiveDistance
)
SET
    ActivityDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 2;

-- DailySteps
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_dailySteps_merged.csv'
IGNORE INTO TABLE DailySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    StepTotal
)
SET
    ActivityDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 2;

-- SleepDay
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_sleepDay_merged.csv'
IGNORE INTO TABLE SleepDay
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    TotalSleepRecords,
    TotalMinutesAsleep,
    TotalTimeInBed
)
SET
    SleepDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    session_id = 2;

-- HeartrateSeconds
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_heartrate_seconds_merged.csv'
IGNORE INTO TABLE HeartrateSeconds
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    BPM
)
SET
    `Time` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_heartrate_seconds_merged.csv'
IGNORE INTO TABLE HeartrateSeconds
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    BPM
)
SET
    `Time` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- HourlyCalories
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_hourlyCalories_merged.csv'
IGNORE INTO TABLE HourlyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Calories
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_hourlyCalories_merged.csv'
IGNORE INTO TABLE HourlyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Calories
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- HourlyIntensities
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_hourlyIntensities_merged.csv'
IGNORE INTO TABLE HourlyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    TotalIntensity,
    AverageIntensity
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_hourlyIntensities_merged.csv'
IGNORE INTO TABLE HourlyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    TotalIntensity,
    AverageIntensity
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- HourlySteps
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_hourlySteps_merged.csv'
IGNORE INTO TABLE HourlySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    StepTotal
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_hourlySteps_merged.csv'
IGNORE INTO TABLE HourlySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    StepTotal
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- MinuteCaloriesNarrow
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_minuteCaloriesNarrow_merged.csv'
IGNORE INTO TABLE MinuteCaloriesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Calories
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_minuteCaloriesNarrow_merged.csv'
IGNORE INTO TABLE MinuteCaloriesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Calories
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- MinuteIntensitiesNarrow
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_minuteIntensitiesNarrow_merged.csv'
IGNORE INTO TABLE MinuteIntensitiesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Intensity
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_minuteIntensitiesNarrow_merged.csv'
IGNORE INTO TABLE MinuteIntensitiesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Intensity
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- MinuteMETsNarrow
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_minuteMETsNarrow_merged.csv'
IGNORE INTO TABLE MinuteMETsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    METs
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_minuteMETsNarrow_merged.csv'
IGNORE INTO TABLE MinuteMETsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    METs
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- MinuteStepsNarrow
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_minuteStepsNarrow_merged.csv'
IGNORE INTO TABLE MinuteStepsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Steps
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_minuteStepsNarrow_merged.csv'
IGNORE INTO TABLE MinuteStepsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    Steps
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- MinuteSleep
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_minuteSleep_merged.csv'
IGNORE INTO TABLE MinuteSleep
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    `value`,
    logId
)
SET
    `date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_minuteSleep_merged.csv'
IGNORE INTO TABLE MinuteSleep
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    `value`,
    logId
)
SET
    `date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    session_id = 2;

-- WeightLogInfo
LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s1_weightLogInfo_merged.csv'
IGNORE INTO TABLE WeightLogInfo
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    WeightKg,
    WeightPounds,
    BMI,
    @m,
    LogId
)
SET
    `Date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    IsManualReport = (@m IN ('True','true','TRUE','1')),
    session_id = 1;

LOAD DATA LOCAL INFILE '/home/yoshi/Downloads/HealthInformatics-main/ingested_data/s2_weightLogInfo_merged.csv'
IGNORE INTO TABLE WeightLogInfo
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    Id,
    @v,
    WeightKg,
    WeightPounds,
    BMI,
    @m,
    LogId
)
SET
    `Date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    IsManualReport = (@m IN ('True','true','TRUE','1')),
    session_id = 2;

-- =====================================================================
-- PART 2: VALIDATION
-- =====================================================================

-- 2a. Row counts per table and session (compare with EDA.py record counts)
SELECT 'DailyActivity' AS tbl, session_id, COUNT(*) AS n FROM DailyActivity GROUP BY session_id
UNION ALL SELECT 'DailyCalories', session_id, COUNT(*) FROM DailyCalories GROUP BY session_id
UNION ALL SELECT 'DailyIntensities', session_id, COUNT(*) FROM DailyIntensities GROUP BY session_id
UNION ALL SELECT 'DailySteps', session_id, COUNT(*) FROM DailySteps GROUP BY session_id
UNION ALL SELECT 'SleepDay', session_id, COUNT(*) FROM SleepDay GROUP BY session_id
UNION ALL SELECT 'HeartrateSeconds', session_id, COUNT(*) FROM HeartrateSeconds GROUP BY session_id
UNION ALL SELECT 'HourlyCalories', session_id, COUNT(*) FROM HourlyCalories GROUP BY session_id
UNION ALL SELECT 'HourlyIntensities', session_id, COUNT(*) FROM HourlyIntensities GROUP BY session_id
UNION ALL SELECT 'HourlySteps', session_id, COUNT(*) FROM HourlySteps GROUP BY session_id
UNION ALL SELECT 'MinuteCaloriesNarrow', session_id, COUNT(*) FROM MinuteCaloriesNarrow GROUP BY session_id
UNION ALL SELECT 'MinuteIntensitiesNarrow', session_id, COUNT(*) FROM MinuteIntensitiesNarrow GROUP BY session_id
UNION ALL SELECT 'MinuteMETsNarrow', session_id, COUNT(*) FROM MinuteMETsNarrow GROUP BY session_id
UNION ALL SELECT 'MinuteStepsNarrow', session_id, COUNT(*) FROM MinuteStepsNarrow GROUP BY session_id
UNION ALL SELECT 'MinuteSleep', session_id, COUNT(*) FROM MinuteSleep GROUP BY session_id
UNION ALL SELECT 'WeightLogInfo', session_id, COUNT(*) FROM WeightLogInfo GROUP BY session_id
ORDER BY tbl, session_id;

SELECT COUNT(*) AS participants FROM Participant;

-- 2b. Date-range sanity: every table's data should fall inside its session window
SELECT da.session_id, MIN(da.ActivityDate) AS first_day, MAX(da.ActivityDate) AS last_day,
       cs.date_collected_start, cs.date_collected_end
FROM DailyActivity da
JOIN CollectionSession cs USING (session_id)
GROUP BY da.session_id, cs.date_collected_start, cs.date_collected_end;

-- 2c. Silent-skip check: IGNORE turns FK / conversion errors into warnings, so a
--     participant missing from Participant would drop rows. These must all be 0.
SELECT 'HeartrateSeconds'   AS tbl, COUNT(*) AS orphans FROM HeartrateSeconds h LEFT JOIN Participant p USING (Id) WHERE p.Id IS NULL
UNION ALL SELECT 'MinuteSleep', COUNT(*) FROM MinuteSleep h LEFT JOIN Participant p USING (Id) WHERE p.Id IS NULL
UNION ALL SELECT 'DailyActivity', COUNT(*) FROM DailyActivity h LEFT JOIN Participant p USING (Id) WHERE p.Id IS NULL;

-- 2d. Daily* tables duplicate DailyActivity columns (DDL note): mismatches should be 0
SELECT COUNT(*) AS step_mismatches
FROM DailySteps ds
JOIN DailyActivity da ON da.Id = ds.Id AND da.ActivityDate = ds.ActivityDay AND da.session_id = ds.session_id
WHERE da.TotalSteps <> ds.StepTotal;

-- =====================================================================
-- PART 3: ANALYTICAL QUERIES (aggregations + window functions)
-- =====================================================================

-- 3a. Per-participant activity profile (aggregation)
SELECT Id,
       COUNT(*)                        AS days_logged,
       ROUND(AVG(TotalSteps))          AS avg_steps,
       ROUND(AVG(Calories))            AS avg_calories,
       ROUND(AVG(VeryActiveMinutes + FairlyActiveMinutes), 1) AS avg_active_min,
       ROUND(AVG(SedentaryMinutes) / 60, 1)                   AS avg_sedentary_hours
FROM DailyActivity
GROUP BY Id
ORDER BY avg_steps DESC;

-- 3b. Average steps by day of week (aggregation)
SELECT DAYOFWEEK(ActivityDate) AS dow, DAYNAME(ActivityDate) AS day_name,
       ROUND(AVG(TotalSteps)) AS avg_steps, ROUND(AVG(Calories)) AS avg_calories
FROM DailyActivity
GROUP BY dow, day_name
ORDER BY dow;

-- 3c. Hour-of-day step profile (aggregation)
SELECT HOUR(ActivityHour) AS hour_of_day, ROUND(AVG(StepTotal), 1) AS avg_steps
FROM HourlySteps
GROUP BY hour_of_day
ORDER BY hour_of_day;

-- 3d. Rank participants by avg steps within each session (RANK / DENSE_RANK)
SELECT session_id, Id, avg_steps,
       RANK()       OVER (PARTITION BY session_id ORDER BY avg_steps DESC) AS step_rank,
       NTILE(4)     OVER (PARTITION BY session_id ORDER BY avg_steps DESC) AS quartile
FROM (SELECT session_id, Id, ROUND(AVG(TotalSteps)) AS avg_steps
      FROM DailyActivity GROUP BY session_id, Id) t
ORDER BY session_id, step_rank;

-- 3e. 7-day moving average of steps per participant (window frame)
SELECT Id, ActivityDate, TotalSteps,
       ROUND(AVG(TotalSteps) OVER (PARTITION BY Id ORDER BY ActivityDate
             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)) AS steps_7d_avg
FROM DailyActivity
ORDER BY Id, ActivityDate;

-- 3f. Day-over-day change in calories (LAG)
SELECT Id, ActivityDate, Calories,
       Calories - LAG(Calories) OVER (PARTITION BY Id ORDER BY ActivityDate) AS calories_change
FROM DailyActivity
ORDER BY Id, ActivityDate;

-- 3g. Running total of steps per participant (cumulative SUM)
SELECT Id, ActivityDate, TotalSteps,
       SUM(TotalSteps) OVER (PARTITION BY Id ORDER BY ActivityDate) AS cumulative_steps
FROM DailyActivity
ORDER BY Id, ActivityDate;

-- 3h. Each participant's most active day (ROW_NUMBER, top-1 per group)
SELECT Id, ActivityDate, TotalSteps
FROM (SELECT Id, ActivityDate, TotalSteps,
             ROW_NUMBER() OVER (PARTITION BY Id ORDER BY TotalSteps DESC) AS rn
      FROM DailyActivity) t
WHERE rn = 1
ORDER BY TotalSteps DESC;

-- 3i. Sleep efficiency and sleep-vs-activity (join + aggregation)
SELECT s.Id,
       ROUND(AVG(s.TotalMinutesAsleep) / 60, 2)                  AS avg_hours_asleep,
       ROUND(AVG(s.TotalMinutesAsleep / s.TotalTimeInBed) * 100, 1) AS sleep_efficiency_pct,
       ROUND(AVG(a.TotalSteps))                                  AS avg_steps
FROM SleepDay s
JOIN DailyActivity a ON a.Id = s.Id AND a.ActivityDate = s.SleepDay AND a.session_id = s.session_id
GROUP BY s.Id
ORDER BY sleep_efficiency_pct DESC;

-- 3j. Resting-heart-rate proxy: lowest-decile BPM per participant (PERCENT_RANK)
SELECT Id, ROUND(AVG(BPM), 1) AS approx_resting_bpm
FROM (SELECT Id, BPM, PERCENT_RANK() OVER (PARTITION BY Id ORDER BY BPM) AS pr
      FROM HeartrateSeconds) t
WHERE pr <= 0.10
GROUP BY Id
ORDER BY approx_resting_bpm;

-- 3k. Weight change per participant (FIRST_VALUE / LAST_VALUE)
SELECT DISTINCT Id,
       FIRST_VALUE(WeightKg) OVER w AS first_weight_kg,
       LAST_VALUE(WeightKg)  OVER w AS last_weight_kg,
       ROUND(LAST_VALUE(WeightKg) OVER w - FIRST_VALUE(WeightKg) OVER w, 2) AS change_kg
FROM WeightLogInfo
WINDOW w AS (PARTITION BY Id ORDER BY `Date`
             ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING);

-- =====================================================================
SET foreign_key_checks = @old_fk;
SET SESSION sql_mode = @old_sql_mode;
