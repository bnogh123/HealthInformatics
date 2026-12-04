-- =====================================================================
-- Fitbit (Kaggle arashnic/fitbit)  --  DML.sql  (MySQL 8.0)
-- Data Manipulation Script: loads the cleaned CSVs in ingested_data_1/ into the
-- schema built by DDL_3NF.sql, then runs validation, aggregation and window-function
-- queries.  RUN DDL_3NF.sql FIRST.
--
-- BEFORE RUNNING
--  1. Run Localized_Ingestion.py / Automated_Ingestion.py, then `EDA.py clean`.
--     Files must be named  s<session>_<name>.csv  (e.g. s1_dailyActivity_merged.csv)
--     and sit in  HealthInformatics/ingested_data_1/.
--  2. Paths are RELATIVE ('ingested_data_1/...'): start the mysql client from the
--     HealthInformatics folder (the working directory), e.g.
--         cd /path/to/HealthInformatics
--         mysql --local-infile=1 -u <user> -p < DDL_3NF.sql
--         mysql --local-infile=1 -u <user> -p < DML.sql
--     (or `SOURCE DML.sql;` from inside that same session). MySQL Workbench has no
--     reliable working directory: there, find/replace 'ingested_data_1/' with the
--     absolute path of the folder, ending in '/'.
--  3. LOCAL INFILE must be enabled on BOTH sides:
--       server :  SET GLOBAL local_infile = 1;          (needs admin rights)
--       client :  mysql --local-infile=1   /  Workbench: Manage Server Connections >
--                 your connection > Advanced > "Others" box: OPT_LOCAL_INFILE=1
--  4. Extra trailing CSV columns (date_collected_start/end, session, sessionID)
--     are ignored on purpose: sessionID comes from the file prefix (s1_/s2_).
--  5. Line endings are assumed to be '\n' (Linux/macOS). On Windows change the
--     LINES TERMINATED BY clauses to '\r\n'.
--  6. Written for the 3NF schema (DDL_3NF.sql): primary keys no longer include
--     sessionID, and AverageIntensity / WeightPounds are not stored (they are
--     read into @skip_* variables so the CSV columns still line up). Rows that
--     appear in both folders are kept once, with sessionID = 1 (loaded first).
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
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_dailyActivity_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(participantID);

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_dailyActivity_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(participantID);

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_sleepDay_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(participantID);

LOAD DATA LOCAL INFILE 'ingested_data_1/s1_weightLogInfo_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(participantID);

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_weightLogInfo_merged.csv'
IGNORE INTO TABLE Participant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(participantID);

-- ---------------------------------------------------------------------
-- 1b. Fact tables (CollectionSession rows 1 and 2 are seeded by DDL.sql)
--     session 1 = 2016-03-12..2016-04-12, session 2 = 2016-04-12..2016-05-12
-- ---------------------------------------------------------------------
-- DailyActivity
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_dailyActivity_merged.csv'
IGNORE INTO TABLE DailyActivity
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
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
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_dailyActivity_merged.csv'
IGNORE INTO TABLE DailyActivity
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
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
    sessionID = 2;

-- DailyCalories
LOAD DATA LOCAL INFILE 'ingested_data_1/s2_dailyCalories_merged.csv'
IGNORE INTO TABLE DailyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Calories
)
SET
    ActivityDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    sessionID = 2;

-- DailyIntensities
LOAD DATA LOCAL INFILE 'ingested_data_1/s2_dailyIntensities_merged.csv'
IGNORE INTO TABLE DailyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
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
    sessionID = 2;

-- DailySteps
LOAD DATA LOCAL INFILE 'ingested_data_1/s2_dailySteps_merged.csv'
IGNORE INTO TABLE DailySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    StepTotal
)
SET
    ActivityDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    sessionID = 2;

-- SleepDay
LOAD DATA LOCAL INFILE 'ingested_data_1/s2_sleepDay_merged.csv'
IGNORE INTO TABLE SleepDay
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    TotalSleepRecords,
    TotalMinutesAsleep,
    TotalTimeInBed
)
SET
    SleepDay = IF(@v LIKE '%/%', STR_TO_DATE(SUBSTRING_INDEX(@v, ' ', 1), '%m/%d/%Y'), SUBSTRING_INDEX(@v, ' ', 1)),
    sessionID = 2;

-- HeartrateSeconds
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_heartrate_seconds_merged.csv'
IGNORE INTO TABLE HeartrateSeconds
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    BPM
)
SET
    `Time` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_heartrate_seconds_merged.csv'
IGNORE INTO TABLE HeartrateSeconds
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    BPM
)
SET
    `Time` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- HourlyCalories
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_hourlyCalories_merged.csv'
IGNORE INTO TABLE HourlyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Calories
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_hourlyCalories_merged.csv'
IGNORE INTO TABLE HourlyCalories
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Calories
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- HourlyIntensities
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_hourlyIntensities_merged.csv'
IGNORE INTO TABLE HourlyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    TotalIntensity,
    @skip_avg_intensity   -- derived (TotalIntensity / 60); not stored in 3NF schema
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_hourlyIntensities_merged.csv'
IGNORE INTO TABLE HourlyIntensities
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    TotalIntensity,
    @skip_avg_intensity   -- derived (TotalIntensity / 60); not stored in 3NF schema
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- HourlySteps
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_hourlySteps_merged.csv'
IGNORE INTO TABLE HourlySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    StepTotal
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_hourlySteps_merged.csv'
IGNORE INTO TABLE HourlySteps
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    StepTotal
)
SET
    ActivityHour = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- MinuteCaloriesNarrow
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_minuteCaloriesNarrow_merged.csv'
IGNORE INTO TABLE MinuteCaloriesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Calories
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_minuteCaloriesNarrow_merged.csv'
IGNORE INTO TABLE MinuteCaloriesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Calories
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- MinuteIntensitiesNarrow
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_minuteIntensitiesNarrow_merged.csv'
IGNORE INTO TABLE MinuteIntensitiesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Intensity
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_minuteIntensitiesNarrow_merged.csv'
IGNORE INTO TABLE MinuteIntensitiesNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Intensity
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- MinuteMETsNarrow
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_minuteMETsNarrow_merged.csv'
IGNORE INTO TABLE MinuteMETsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    METs
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_minuteMETsNarrow_merged.csv'
IGNORE INTO TABLE MinuteMETsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    METs
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- MinuteStepsNarrow
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_minuteStepsNarrow_merged.csv'
IGNORE INTO TABLE MinuteStepsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Steps
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_minuteStepsNarrow_merged.csv'
IGNORE INTO TABLE MinuteStepsNarrow
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    Steps
)
SET
    ActivityMinute = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- MinuteSleep
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_minuteSleep_merged.csv'
IGNORE INTO TABLE MinuteSleep
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    `value`,
    logId
)
SET
    `date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_minuteSleep_merged.csv'
IGNORE INTO TABLE MinuteSleep
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    `value`,
    logId
)
SET
    `date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    sessionID = 2;

-- WeightLogInfo
LOAD DATA LOCAL INFILE 'ingested_data_1/s1_weightLogInfo_merged.csv'
IGNORE INTO TABLE WeightLogInfo
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    WeightKg,
    @skip_weight_lbs,     -- derived from WeightKg; not stored in 3NF schema
    BMI,
    @m,
    LogId
)
SET
    `Date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    IsManualReport = (@m IN ('True','true','TRUE','1')),
    sessionID = 1;

LOAD DATA LOCAL INFILE 'ingested_data_1/s2_weightLogInfo_merged.csv'
IGNORE INTO TABLE WeightLogInfo
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    participantID,
    @v,
    WeightKg,
    @skip_weight_lbs,     -- derived from WeightKg; not stored in 3NF schema
    BMI,
    @m,
    LogId
)
SET
    `Date` = IF(@v LIKE '%/%', STR_TO_DATE(@v, '%m/%d/%Y %I:%i:%s %p'), @v),
    IsManualReport = (@m IN ('True','true','TRUE','1')),
    sessionID = 2;

-- =====================================================================
-- PART 2: VALIDATION
-- =====================================================================

-- 2a. Row counts per table and session (compare with EDA.py record counts)
SELECT 'DailyActivity' AS tbl, sessionID, COUNT(*) AS n FROM DailyActivity GROUP BY sessionID
UNION ALL SELECT 'DailyCalories', sessionID, COUNT(*) FROM DailyCalories GROUP BY sessionID
UNION ALL SELECT 'DailyIntensities', sessionID, COUNT(*) FROM DailyIntensities GROUP BY sessionID
UNION ALL SELECT 'DailySteps', sessionID, COUNT(*) FROM DailySteps GROUP BY sessionID
UNION ALL SELECT 'SleepDay', sessionID, COUNT(*) FROM SleepDay GROUP BY sessionID
UNION ALL SELECT 'HeartrateSeconds', sessionID, COUNT(*) FROM HeartrateSeconds GROUP BY sessionID
UNION ALL SELECT 'HourlyCalories', sessionID, COUNT(*) FROM HourlyCalories GROUP BY sessionID
UNION ALL SELECT 'HourlyIntensities', sessionID, COUNT(*) FROM HourlyIntensities GROUP BY sessionID
UNION ALL SELECT 'HourlySteps', sessionID, COUNT(*) FROM HourlySteps GROUP BY sessionID
UNION ALL SELECT 'MinuteCaloriesNarrow', sessionID, COUNT(*) FROM MinuteCaloriesNarrow GROUP BY sessionID
UNION ALL SELECT 'MinuteIntensitiesNarrow', sessionID, COUNT(*) FROM MinuteIntensitiesNarrow GROUP BY sessionID
UNION ALL SELECT 'MinuteMETsNarrow', sessionID, COUNT(*) FROM MinuteMETsNarrow GROUP BY sessionID
UNION ALL SELECT 'MinuteStepsNarrow', sessionID, COUNT(*) FROM MinuteStepsNarrow GROUP BY sessionID
UNION ALL SELECT 'MinuteSleep', sessionID, COUNT(*) FROM MinuteSleep GROUP BY sessionID
UNION ALL SELECT 'WeightLogInfo', sessionID, COUNT(*) FROM WeightLogInfo GROUP BY sessionID
ORDER BY tbl, sessionID;

SELECT COUNT(*) AS participants FROM Participant;

-- 2b. Date-range sanity: every table's data should fall inside its session window
SELECT da.sessionID, MIN(da.ActivityDate) AS first_day, MAX(da.ActivityDate) AS last_day,
       cs.date_collected_start, cs.date_collected_end
FROM DailyActivity da
JOIN CollectionSession cs USING (sessionID)
GROUP BY da.sessionID, cs.date_collected_start, cs.date_collected_end;

-- 2c. Silent-skip check: IGNORE turns FK / conversion errors into warnings, so a
--     participant missing from Participant would drop rows. These must all be 0.
SELECT 'HeartrateSeconds'   AS tbl, COUNT(*) AS orphans FROM HeartrateSeconds h LEFT JOIN Participant p USING (participantID) WHERE p.participantID IS NULL
UNION ALL SELECT 'MinuteSleep', COUNT(*) FROM MinuteSleep h LEFT JOIN Participant p USING (participantID) WHERE p.participantID IS NULL
UNION ALL SELECT 'DailyActivity', COUNT(*) FROM DailyActivity h LEFT JOIN Participant p USING (participantID) WHERE p.participantID IS NULL;

-- 2d. Daily* tables duplicate DailyActivity columns (DDL note): mismatches should be 0
--     (joined on participantID + day only: sessionID is no longer part of the key)
SELECT COUNT(*) AS step_mismatches
FROM DailySteps ds
JOIN DailyActivity da ON da.participantID = ds.participantID AND da.ActivityDate = ds.ActivityDay
WHERE da.TotalSteps <> ds.StepTotal;


-- =====================================================================
-- PART 3: ANALYTICAL QUERIES (aggregations + window functions)
-- =====================================================================

-- 3a. Per-participant activity profile (aggregation)
SELECT participantID,
       COUNT(*)                        AS days_logged,
       ROUND(AVG(TotalSteps))          AS avg_steps,
       ROUND(AVG(Calories))            AS avg_calories,
       ROUND(AVG(VeryActiveMinutes + FairlyActiveMinutes), 1) AS avg_active_min,
       ROUND(AVG(SedentaryMinutes) / 60, 1)                   AS avg_sedentary_hours
FROM DailyActivity
GROUP BY participantID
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
SELECT sessionID, participantID, avg_steps,
       RANK()       OVER (PARTITION BY sessionID ORDER BY avg_steps DESC) AS step_rank,
       NTILE(4)     OVER (PARTITION BY sessionID ORDER BY avg_steps DESC) AS quartile
FROM (SELECT sessionID, participantID, ROUND(AVG(TotalSteps)) AS avg_steps
      FROM DailyActivity GROUP BY sessionID, participantID) t
ORDER BY sessionID, step_rank;

-- 3e. 7-day moving average of steps per participant (window frame)
SELECT participantID, ActivityDate, TotalSteps,
       ROUND(AVG(TotalSteps) OVER (PARTITION BY participantID ORDER BY ActivityDate
             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)) AS steps_7d_avg
FROM DailyActivity
ORDER BY participantID, ActivityDate;

-- 3f. Day-over-day change in calories (LAG)
SELECT participantID, ActivityDate, Calories,
       CAST(Calories AS SIGNED) - LAG(CAST(Calories AS SIGNED)) OVER (PARTITION BY participantID ORDER BY ActivityDate) AS calories_change
FROM DailyActivity
ORDER BY participantID, ActivityDate;

-- 3g. Running total of steps per participant (cumulative SUM)
SELECT participantID, ActivityDate, TotalSteps,
       SUM(TotalSteps) OVER (PARTITION BY participantID ORDER BY ActivityDate) AS cumulative_steps
FROM DailyActivity
ORDER BY participantID, ActivityDate;

-- 3h. Each participant's most active day (ROW_NUMBER, top-1 per group)
SELECT participantID, ActivityDate, TotalSteps
FROM (SELECT participantID, ActivityDate, TotalSteps,
             ROW_NUMBER() OVER (PARTITION BY participantID ORDER BY TotalSteps DESC) AS rn
      FROM DailyActivity) t
WHERE rn = 1
ORDER BY TotalSteps DESC;

-- 3i. Sleep efficiency and sleep-vs-activity (join + aggregation)
SELECT s.participantID,
       ROUND(AVG(s.TotalMinutesAsleep) / 60, 2)                  AS avg_hours_asleep,
       ROUND(AVG(s.TotalMinutesAsleep / s.TotalTimeInBed) * 100, 1) AS sleep_efficiency_pct,
       ROUND(AVG(a.TotalSteps))                                  AS avg_steps
FROM SleepDay s
JOIN DailyActivity a ON a.participantID = s.participantID AND a.ActivityDate = s.SleepDay
GROUP BY s.participantID
ORDER BY sleep_efficiency_pct DESC;

-- 3j. Resting-heart-rate proxy: lowest-decile BPM per participant (PERCENT_RANK)
SELECT participantID, ROUND(AVG(BPM), 1) AS approx_resting_bpm
FROM (SELECT participantID, BPM, PERCENT_RANK() OVER (PARTITION BY participantID ORDER BY BPM) AS pr
      FROM HeartrateSeconds) t
WHERE pr <= 0.10
GROUP BY participantID
ORDER BY approx_resting_bpm;

-- 3k. Weight change per participant (FIRST_VALUE / LAST_VALUE)
SELECT DISTINCT participantID,
       FIRST_VALUE(WeightKg) OVER w AS first_weight_kg,
       LAST_VALUE(WeightKg)  OVER w AS last_weight_kg,
       ROUND(LAST_VALUE(WeightKg) OVER w - FIRST_VALUE(WeightKg) OVER w, 2) AS change_kg
FROM WeightLogInfo
WINDOW w AS (PARTITION BY participantID ORDER BY `Date`
             ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING);

-- =====================================================================
SET foreign_key_checks = @old_fk;
SET SESSION sql_mode = @old_sql_mode;