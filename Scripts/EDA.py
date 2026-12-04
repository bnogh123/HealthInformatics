# Data Profiling & Cleaning
# separate the profiling and cleaning portions

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import os
import argparse
import regex as re

folder_path = Path("ingested_data_1/")

def parse():
    parser = argparse.ArgumentParser(description="Process some files.")
    parser.add_argument(
        "type",
        nargs="?",
        default="eda",
        choices=["eda", "clean"],
        help="Switch between eda and data cleanup",
    )
    return parser.parse_args().type

def record_counts():
    counts = {file.name: len(pd.read_csv(file, usecols=[0]))for file in folder_path.glob("*.csv")}

    summary_df = pd.DataFrame(list(counts.items()), columns=["File", "Record_Count"])
    print(summary_df)

def schema_documentation_null_analysis():
    for file_path in folder_path.glob("*.csv"):
        print(f"=== Schema for: {os.path.basename(file_path)} ===")
        df = pd.read_csv(file_path)
        df.info()
        print(df.isna().sum())
        print("\n")
    # s1_weightLogInfo_merged.csv & s2: Fat -- 31 null or missing values -- why? MNAR

def deduplication():
    # minuteSleep has 525 exact duplicate rows, so you need drop_duplicates() in Ingestion.py or the PK will reject them
    df1 = pd.read_csv('ingested_data_1/s1_minuteSleep_merged.csv')
    df1 = df1.drop_duplicates()
    df1.to_csv('ingested_data_1/s1_minuteSleep_merged.csv', index=False)
    df2 = pd.read_csv('ingested_data_1/s2_minuteSleep_merged.csv')
    df2 = df2.drop_duplicates()
    df2.to_csv('ingested_data_1/s2_minuteSleep_merged.csv', index=False)
    

# type casting
# 1. To DATETIME: hourly* files + wide files --> ActivityHour
# 2. To DATETIME: minute*Narrow files --> ActivityMinute
# 3. to datetime: heartrate_seconds.Time
# 4. to datetime: minuteSleep.date
# 5. to datetime: weightLogInfo.Date
# 6. to date: dailyActivity.ActivityDate
# 7. to date: dailyCalories.ActivityDay, dailyIntensities.ActivityDay, dailySteps.ActivityDay
# 8. to date: sleepDay.SleepDay
# 9. to boolean: weightLogInfo.IsManualReport
def type_casting():
    df = pd.read_csv("ingested_data_1/s1_weightLogInfo_merged.csv", dtype={"IsManualReport": bool})
    df.to_csv("ingested_data_1/s1_weightLogInfo_merged.csv", index=False)


# imputation strategies
# drop the fat column in both s1 and s2 -- its not necessary when there are only four collected values in total
# it's most likely missing MNAR, so we could also replace the null values with a "missingness" value or perform sensitivity analysis
def imputation():
    df1 = pd.read_csv('ingested_data_1/s1_weightLogInfo_merged.csv')
    df2 = pd.read_csv('ingested_data_1/s2_weightLogInfo_merged.csv')
    df1 = df1.drop(columns=['Fat'], errors="ignore")
    df2 = df2.drop(columns=['Fat'], errors="ignore")
    df1.to_csv('ingested_data_1/s1_weightLogInfo_merged.csv', index=False)
    df2.to_csv('ingested_data_1/s2_weightLogInfo_merged.csv', index=False)

def merge_wide_narrow(narrow_path, wide_path, value_col):
    # narrow: Id, ActivityMinute, <value_col>   (+ 'session' from ingestion)
    narrow = pd.read_csv(narrow_path)
    narrow["ActivityMinute"] = pd.to_datetime(narrow["ActivityMinute"], format="%m/%d/%Y %I:%M:%S %p")
    narrow = narrow[["Id", "ActivityMinute", value_col]]

    # wide: Id, ActivityHour, <value_col>00 ... <value_col>59  (+ 'session')
    wide = pd.read_csv(wide_path)
    wide["ActivityHour"] = pd.to_datetime(wide["ActivityHour"], format="%m/%d/%Y %I:%M:%S %p")
    minute_cols = [c for c in wide.columns if re.fullmatch(rf"{value_col}\d{{2}}", c)]
    long = wide.melt(id_vars=["Id", "ActivityHour"], value_vars=minute_cols,
                     var_name="minute", value_name=value_col)
    long["ActivityMinute"] = long["ActivityHour"] + pd.to_timedelta(
        long["minute"].str[len(value_col):].astype(int), unit="m")
    long = long[["Id", "ActivityMinute", value_col]]

    return (pd.concat([narrow, long], ignore_index=True)
              .drop_duplicates(["Id", "ActivityMinute"])
              .sort_values(["Id", "ActivityMinute"], ignore_index=True))

def merge_all():
    calories = merge_wide_narrow("ingested_data_1/s2_minuteCaloriesNarrow_merged.csv", "ingested_data_1/s2_minuteCaloriesWide_merged.csv", "Calories") # error
    intensities = merge_wide_narrow("ingested_data_1/s2_minuteIntensitiesNarrow_merged.csv", "ingested_data_1/s2_minuteIntensitiesWide_merged.csv", "Intensity")
    steps = merge_wide_narrow("ingested_data_1/s2_minuteStepsNarrow_merged.csv", "ingested_data_1/s2_minuteStepsWide_merged.csv", "Steps")
    for df in (calories, intensities, steps):
        df["session_id"] = 2
    calories.to_csv("ingested_data_1/s2_minuteCaloriesNarrow_merged.csv", index=False)
    intensities.to_csv("ingested_data_1/s2_minuteIntensitiesNarrow_merged.csv", index=False)
    steps.to_csv("ingested_data_1/s2_minuteStepsNarrow_merged.csv", index=False)


# statistical anomalies

# correlations
OUTPUT_DIR = Path("eda_output")


# combine s1 and s2 files for one table 
def load_table(name, time_col):
    parts = [pd.read_csv(p).assign(session_id=s)
             for s in (1, 2) if (p := folder_path / f"s{s}_{name}_merged.csv").exists()]
    df = pd.concat(parts, ignore_index=True)
    fmt = "%m/%d/%Y" if name in ("dailyActivity",) else "%m/%d/%Y %I:%M:%S %p"
    df[time_col] = pd.to_datetime(df[time_col], format=fmt)
    return df.sort_values("session_id").drop_duplicates(["Id", time_col], keep="last")


# one row per participant-day: activity + sleep + resting heart rate 
def daily_dataset():
    daily = load_table("dailyActivity", "ActivityDate")
    daily["non_wear_day"] = (daily["TotalSteps"] == 0) & (daily["SedentaryMinutes"] == 1440)

    sleep = load_table("sleepDay", "SleepDay").rename(columns={"SleepDay": "ActivityDate"})
    sleep = sleep[["Id", "ActivityDate", "TotalMinutesAsleep"]]

    hr = load_table("heartrate_seconds", "Time")
    hr["ActivityDate"] = hr["Time"].dt.normalize()
    resting = (hr.groupby(["Id", "ActivityDate"])["Value"].quantile(0.10)
                 .rename("RestingHR").reset_index())

    daily = daily.merge(sleep, on=["Id", "ActivityDate"], how="left")
    daily = daily.merge(resting, on=["Id", "ActivityDate"], how="left")
    return daily, hr


def save_hist(series, title, xlabel, filename, bins=40, log_y=False):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(series.dropna(), bins=bins, color="#2a78d6", edgecolor="white")
    if log_y:
        ax.set_yscale("log")
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Count")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / filename, dpi=150)
    plt.close(fig)


# summary stats + histograms (w/o nonwear days )
def key_distributions(daily, hr):
    worn = daily[~daily["non_wear_day"]]
    measures = {"TotalSteps": worn["TotalSteps"], "Calories": worn["Calories"],
                "SedentaryMinutes": worn["SedentaryMinutes"],
                "TotalMinutesAsleep": worn["TotalMinutesAsleep"], "HeartRate_bpm": hr["Value"]}
    summary = pd.DataFrame({name: s.describe() for name, s in measures.items()}).T
    summary["skew"] = [s.skew() for s in measures.values()]
    summary = summary.round(2)
    summary.to_csv(OUTPUT_DIR / "distributions_summary.csv")
    print("=== Key distributions ===\n", summary.to_string(), "\n")

    save_hist(worn["TotalSteps"], "Daily steps per participant-day", "Steps", "dist_daily_steps.png")
    save_hist(hr["Value"], "Heart-rate readings", "BPM", "dist_heart_rate.png",
              bins=range(30, 215, 5), log_y=True)


# flag anomalies 
def statistical_anomalies(daily, hr):
    worn = daily[~daily["non_wear_day"]]
    asleep = daily["TotalMinutesAsleep"].dropna()

    def iqr_outliers(s):
        q1, q3 = s.quantile(.25), s.quantile(.75)
        return (s < q1 - 1.5 * (q3 - q1)) | (s > q3 + 1.5 * (q3 - q1))

    checks = {
        "Non-wear days (0 steps, 1,440 sedentary min)": daily["non_wear_day"],
        "Heart rate outside 40-200 bpm": (hr["Value"] < 40) | (hr["Value"] > 200),
        "Daily steps IQR outliers": iqr_outliers(worn["TotalSteps"]),
        "Daily calories IQR outliers": iqr_outliers(worn["Calories"]),
        "Sleep under 2 hours": asleep < 120,
        "Sleep over 12 hours": asleep > 720,
    }
    result = pd.DataFrame([{"check": k, "flagged": int(m.sum()), "out_of": len(m),
                            "pct": round(100 * m.mean(), 3)} for k, m in checks.items()])
    result.to_csv(OUTPUT_DIR / "anomalies_summary.csv", index=False)
    print("=== Statistical anomalies ===\n", result.to_string(index=False), "\n")


# spearman correlations  (skewed )
def correlations(daily):
    cols = ["TotalSteps", "Calories", "VeryActiveMinutes", "SedentaryMinutes",
            "TotalMinutesAsleep", "RestingHR"]
    corr = daily.loc[~daily["non_wear_day"], cols].corr(method="spearman")
    corr.round(3).to_csv(OUTPUT_DIR / "correlations_spearman.csv")
    print("=== Spearman correlations ===\n", corr.round(2).to_string(), "\n")

    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=9)
    ax.set_title("Spearman correlation, daily measures", loc="left", fontweight="bold")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "correlation_heatmap.png", dpi=150)
    plt.close(fig)


def run_eda():
    OUTPUT_DIR.mkdir(exist_ok=True)
    daily, hr = daily_dataset()
    key_distributions(daily, hr)
    statistical_anomalies(daily, hr)
    correlations(daily)

if __name__ == "__main__":
    condition = parse()

    match condition:
        case "eda":
            record_counts()
            schema_documentation_null_analysis()
            run_eda()
        case "clean":
            deduplication()
            merge_all()
            type_casting()
            imputation()
            print("Data cleanup successful!")
        case _:
            print("Unknown value: use the keywords eda or clean")
