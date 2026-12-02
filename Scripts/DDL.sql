-- =====================================================================
-- Fitbit (Kaggle arashnic/fitbit) DDL -- 3NF schema
-- =====================================================================

CREATE DATABASE IF NOT EXISTS fitbit
DEFAULT CHARACTER SET utf8mb4
DEFAULT COLLATE utf8mb4_0900_ai_ci;
USE fitbit;

DROP TABLE IF EXISTS SleepDay;
DROP TABLE IF EXISTS DailySteps;
DROP TABLE IF EXISTS DailyIntensities;
DROP TABLE IF EXISTS DailyCalories;
DROP TABLE IF EXISTS WeightLogInfo;
DROP TABLE IF EXISTS MinuteSleep;
DROP TABLE IF EXISTS MinuteStepsNarrow;
DROP TABLE IF EXISTS MinuteMETsNarrow;
DROP TABLE IF EXISTS MinuteIntensitiesNarrow;
DROP TABLE IF EXISTS MinuteCaloriesNarrow;
DROP TABLE IF EXISTS HourlySteps;
DROP TABLE IF EXISTS HourlyIntensities;
DROP TABLE IF EXISTS HourlyCalories;
DROP TABLE IF EXISTS HeartrateSeconds;
DROP TABLE IF EXISTS DailyActivity;
DROP TABLE IF EXISTS Participant;
DROP TABLE IF EXISTS CollectionSession;

-- ---------------------------------------------------------------------
-- Collection sessions (one row per collection window)
-- ---------------------------------------------------------------------
CREATE TABLE CollectionSession (
    sessionID TINYINT UNSIGNED NOT NULL AUTO_INCREMENT,
    date_collected_start DATETIME NOT NULL,
    date_collected_end DATETIME NOT NULL,
    PRIMARY KEY (sessionID),
    UNIQUE KEY uq_session_window (date_collected_start, date_collected_end),
    CONSTRAINT chk_session_window CHECK (date_collected_end >= date_collected_start)
)
ENGINE=InnoDB;

-- Seed: windows observed in the two folders
-- REPLACE IF SESSION DATES ARE DIFFERENT IN THE ORIGINAL DATA
--   session 1: first folder  (data 2016-03-12 .. 2016-04-12)
--   session 2: second folder (data 2016-04-12 .. 2016-05-12)
INSERT INTO CollectionSession (sessionID, date_collected_start, date_collected_end)
VALUES (1, '2016-03-12 00:00:00', '2016-04-12 23:59:59'),
       (2, '2016-04-12 00:00:00', '2016-05-12 23:59:59');

-- ---------------------------------------------------------------------
-- Participant (the `participantID` shared by every file; parent for all FKs)
-- ---------------------------------------------------------------------
CREATE TABLE Participant (
    participantID BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- dailyActivity_merged.csv   (key: participantID + ActivityDate)
-- ---------------------------------------------------------------------
CREATE TABLE DailyActivity (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityDate DATE NOT NULL,
    TotalSteps INT UNSIGNED NOT NULL,
    TotalDistance DOUBLE NOT NULL,
    TrackerDistance DOUBLE NOT NULL,
    LoggedActivitiesDistance DOUBLE NOT NULL,
    VeryActiveDistance DOUBLE NOT NULL,
    ModeratelyActiveDistance DOUBLE NOT NULL,
    LightActiveDistance DOUBLE NOT NULL,
    SedentaryActiveDistance DOUBLE NOT NULL,
    VeryActiveMinutes SMALLINT UNSIGNED NOT NULL,
    FairlyActiveMinutes SMALLINT UNSIGNED NOT NULL,
    LightlyActiveMinutes SMALLINT UNSIGNED NOT NULL,
    SedentaryMinutes SMALLINT UNSIGNED NOT NULL,
    Calories INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityDate),
    KEY idx_da_session (sessionID),
    CONSTRAINT fk_da_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_da_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- dailyCalories / dailyIntensities / dailySteps   (key: participantID + ActivityDay)
-- Each is in 3NF on its own. Their values repeat DailyActivity columns
-- (kept as tables because every source CSV gets a table).
-- ---------------------------------------------------------------------
CREATE TABLE DailyCalories (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityDay DATE NOT NULL,
    Calories INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityDay),
    KEY idx_dcal_session (sessionID),
    CONSTRAINT fk_dcal_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_dcal_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE DailyIntensities (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityDay DATE NOT NULL,
    SedentaryMinutes SMALLINT UNSIGNED NOT NULL,
    LightlyActiveMinutes SMALLINT UNSIGNED NOT NULL,
    FairlyActiveMinutes SMALLINT UNSIGNED NOT NULL,
    VeryActiveMinutes SMALLINT UNSIGNED NOT NULL,
    SedentaryActiveDistance DOUBLE NOT NULL,
    LightActiveDistance DOUBLE NOT NULL,
    ModeratelyActiveDistance DOUBLE NOT NULL,
    VeryActiveDistance DOUBLE NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityDay),
    KEY idx_dint_session (sessionID),
    CONSTRAINT fk_dint_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_dint_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE DailySteps (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityDay DATE NOT NULL,
    StepTotal INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityDay),
    KEY idx_dst_session (sessionID),
    CONSTRAINT fk_dst_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_dst_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- heartrate_seconds_merged.csv   (key: participantID + Time)
-- ---------------------------------------------------------------------
CREATE TABLE HeartrateSeconds (
    participantID BIGINT UNSIGNED NOT NULL,
    `Time` DATETIME NOT NULL,
    BPM SMALLINT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, `Time`),
    KEY idx_hr_session (sessionID),
    CONSTRAINT fk_hr_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_hr_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- hourly tables   (key: participantID + ActivityHour)
-- ---------------------------------------------------------------------
CREATE TABLE HourlyCalories (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityHour DATETIME NOT NULL,
    Calories INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityHour),
    KEY idx_hc_session (sessionID),
    CONSTRAINT fk_hc_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_hc_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- AverageIntensity (= TotalIntensity / 60) intentionally omitted: derived.
CREATE TABLE HourlyIntensities (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityHour DATETIME NOT NULL,
    TotalIntensity INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityHour),
    KEY idx_hi_session (sessionID),
    CONSTRAINT fk_hi_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_hi_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE HourlySteps (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityHour DATETIME NOT NULL,
    StepTotal INT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityHour),
    KEY idx_hs_session (sessionID),
    CONSTRAINT fk_hs_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_hs_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- minute "narrow" tables   (key: participantID + ActivityMinute)
-- ---------------------------------------------------------------------
CREATE TABLE MinuteCaloriesNarrow (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityMinute DATETIME NOT NULL,
    Calories DOUBLE NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityMinute),
    KEY idx_mc_session (sessionID),
    CONSTRAINT fk_mc_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_mc_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE MinuteIntensitiesNarrow (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityMinute DATETIME NOT NULL,
    Intensity TINYINT UNSIGNED NOT NULL, -- 0-3
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityMinute),
    KEY idx_mi_session (sessionID),
    CONSTRAINT fk_mi_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_mi_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE MinuteMETsNarrow (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityMinute DATETIME NOT NULL,
    METs SMALLINT UNSIGNED NOT NULL, -- Fitbit stores METs x10
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityMinute),
    KEY idx_mm_session (sessionID),
    CONSTRAINT fk_mm_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_mm_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

CREATE TABLE MinuteStepsNarrow (
    participantID BIGINT UNSIGNED NOT NULL,
    ActivityMinute DATETIME NOT NULL,
    Steps SMALLINT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, ActivityMinute),
    KEY idx_ms_session (sessionID),
    CONSTRAINT fk_ms_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_ms_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- minuteSleep_merged.csv   (key: participantID + date)
-- Source has exact duplicate rows: drop_duplicates on (participantID, date) before loading.
-- value: 1 = asleep, 2 = restless, 3 = awake
-- ---------------------------------------------------------------------
CREATE TABLE MinuteSleep (
    participantID BIGINT UNSIGNED NOT NULL,
    `date` DATETIME NOT NULL,
    `value` TINYINT UNSIGNED NOT NULL,
    logId BIGINT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, `date`),
    KEY idx_sleep_logId (logId),
    KEY idx_sleep_session (sessionID),
    CONSTRAINT fk_sl_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_sl_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- weightLogInfo_merged.csv   (candidate keys: (participantID, LogId) and (participantID, Date))
-- WeightPounds omitted: derived from WeightKg (lbs = kg * 2.20462).
-- Fat is NULL for most rows.
-- ---------------------------------------------------------------------
CREATE TABLE WeightLogInfo (
    participantID BIGINT UNSIGNED NOT NULL,
    `Date` DATETIME NOT NULL,
    WeightKg DOUBLE NOT NULL,
    Fat DOUBLE NULL,
    BMI DOUBLE NOT NULL,
    IsManualReport BOOLEAN NOT NULL, -- CSV has 'True'/'False' text; convert to 1/0
    LogId BIGINT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, LogId),
    UNIQUE KEY uq_weight_id_date (participantID, `Date`),
    KEY idx_wt_session (sessionID),
    CONSTRAINT fk_wt_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_wt_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- sleepDay_merged.csv   (key: participantID + SleepDay; second folder only)
-- Source has 3 exact duplicate rows: drop them.
-- ---------------------------------------------------------------------
CREATE TABLE SleepDay (
    participantID BIGINT UNSIGNED NOT NULL,
    SleepDay DATE NOT NULL,
    TotalSleepRecords TINYINT UNSIGNED NOT NULL,
    TotalMinutesAsleep SMALLINT UNSIGNED NOT NULL,
    TotalTimeInBed SMALLINT UNSIGNED NOT NULL,
    sessionID TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (participantID, SleepDay),
    KEY idx_sd_session (sessionID),
    CONSTRAINT fk_sd_participant FOREIGN KEY (participantID) REFERENCES Participant (participantID),
    CONSTRAINT fk_sd_session FOREIGN KEY (sessionID) REFERENCES CollectionSession (sessionID)
)
ENGINE=InnoDB;