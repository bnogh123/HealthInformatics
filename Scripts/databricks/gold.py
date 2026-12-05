# Databricks notebook source
# MAGIC %md
# MAGIC # 03 - Gold: star schema + dashboard aggregates
# MAGIC **Stakeholder:** wellness-program manager.
# MAGIC **Business questions answered**
# MAGIC 1. Who is engaged vs. disengaged (activity tiers, non-wear rate)?  -> `agg_participant_summary`
# MAGIC 2. Is activity trending up or down for each person?  -> `agg_daily_trends`, `agg_weekly_activity`
# MAGIC 3. Which days / hours should challenges and nudges target?  -> `agg_weekday_pattern`, `agg_hourly_profile`
# MAGIC 4. Does a poor night's sleep reduce next-day activity?  -> `agg_sleep_next_day`
# MAGIC 5. Is weight changing for those who log it?  -> `agg_weight_progress`
# MAGIC
# MAGIC **Star schema:** `dim_participant`, `dim_date`, `dim_session`; `fact_daily_activity`, `fact_hourly_activity`, `fact_heart_rate_daily`.
# MAGIC
# MAGIC **SCD strategy:** dimensions are Type 1 (overwrite). Participant IDs are pseudonymous and the
# MAGIC attributes are derived from observed data, so there is no history worth versioning.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window

dbutils.widgets.text("catalog", "workspace")
CATALOG = dbutils.widgets.get("catalog")


def S(table):
    return spark.table(f"{CATALOG}.silver.{table}")


def save(df, name):
    (df.withColumn("_gold_loaded_at", F.current_timestamp())
       .write.format("delta").mode("overwrite").option("overwriteSchema", "true")
       .saveAsTable(f"{CATALOG}.gold.{name}"))
    print(f"gold.{name:<28} {spark.table(f'{CATALOG}.gold.{name}').count():>10,} rows")


def date_key(col):
    return F.date_format(col, "yyyyMMdd").cast("int")

# COMMAND ----------
# MAGIC %md ## Dimensions

# COMMAND ----------

# dim_date: one row per calendar day spanning every date seen in the data
ranges = []
for table, col in [("dailyactivity", "activity_date"), ("hourlysteps", "activity_hour"), ("heartrateseconds", "reading_time")]:
    ranges.append(S(table).select(F.min(F.to_date(col)).alias("mn"), F.max(F.to_date(col)).alias("mx")).first())
d_min = min(r["mn"] for r in ranges if r["mn"])
d_max = max(r["mx"] for r in ranges if r["mx"])

dim_date = (spark.sql(f"SELECT explode(sequence(DATE'{d_min}', DATE'{d_max}', INTERVAL 1 DAY)) AS full_date")
    .select(
        date_key("full_date").alias("date_key"),
        "full_date",
        F.year("full_date").alias("year"),
        F.month("full_date").alias("month"),
        F.date_format("full_date", "MMMM").alias("month_name"),
        F.dayofmonth("full_date").alias("day_of_month"),
        F.weekofyear("full_date").alias("week_of_year"),
        (((F.dayofweek("full_date") + 5) % 7) + 1).alias("day_of_week_iso"),   # Monday = 1
        F.date_format("full_date", "EEEE").alias("day_name"),
        F.dayofweek("full_date").isin(1, 7).alias("is_weekend"),
    ))
save(dim_date, "dim_date")

# COMMAND ----------

dim_session = S("collectionsession").select(
    "session_id", "date_collected_start", "date_collected_end",
    F.concat(F.lit("Session "), F.col("session_id")).alias("session_label"))
save(dim_session, "dim_session")

# COMMAND ----------

# dim_participant: pseudonymous ID + data-availability attributes (which devices/logs they used)
da = S("dailyactivity").groupBy("participant_id").agg(
    F.min("activity_date").alias("first_activity_date"),
    F.max("activity_date").alias("last_activity_date"),
    F.countDistinct("activity_date").alias("days_tracked"),
    F.countDistinct("session_id").alias("sessions_present"))

def has(table, flag):
    return S(table).select("participant_id").distinct().withColumn(flag, F.lit(True))

dim_participant = (S("participant").select("participant_id")
    .join(da, "participant_id", "left")
    .join(has("heartrateseconds", "has_heart_rate"), "participant_id", "left")
    .join(has("sleepday", "has_sleep_log"), "participant_id", "left")
    .join(has("weightloginfo", "has_weight_log"), "participant_id", "left")
    .fillna(False, subset=["has_heart_rate", "has_sleep_log", "has_weight_log"]))
save(dim_participant, "dim_participant")

# COMMAND ----------
# MAGIC %md ## Facts

# COMMAND ----------

# fact_heart_rate_daily: out-of-range readings (<40 or >200 bpm) excluded; resting HR = 10th percentile (as in EDA.py)
fact_hr = (S("heartrateseconds").filter(~F.col("bpm_out_of_range"))
    .withColumn("activity_date", F.to_date("reading_time"))
    .groupBy("participant_id", "activity_date")
    .agg(F.count("*").alias("hr_readings"),
         F.round(F.avg("bpm"), 1).alias("avg_hr"),
         F.min("bpm").alias("min_hr"),
         F.max("bpm").alias("max_hr"),
         F.percentile_approx("bpm", 0.10).alias("resting_hr"))
    .withColumn("date_key", date_key("activity_date")))
save(fact_hr, "fact_heart_rate_daily")

# COMMAND ----------

# fact_daily_activity: grain = participant x day (activity + sleep + heart rate)
sleep = S("sleepday").select(
    "participant_id", F.col("sleep_day").alias("activity_date"),
    "total_sleep_records", "total_minutes_asleep", "total_time_in_bed", "sleep_efficiency", "sleep_implausible")

hr_slim = fact_hr.select("participant_id", "activity_date", "avg_hr", "resting_hr")

fact_daily = (S("dailyactivity")
    .drop("_bronze_batch_id", "_silver_processed_at")
    .join(sleep, ["participant_id", "activity_date"], "left")
    .join(hr_slim, ["participant_id", "activity_date"], "left")
    .withColumn("date_key", date_key("activity_date")))
save(fact_daily, "fact_daily_activity")

# COMMAND ----------

# fact_hourly_activity: grain = participant x hour (steps + calories + intensity)
key = ["participant_id", "activity_hour"]
hc = S("hourlycalories").select(*key, "calories", F.col("session_id").alias("s_cal"))
hi = S("hourlyintensities").select(*key, "total_intensity", F.col("session_id").alias("s_int"))
hs = S("hourlysteps").select(*key, "step_total", F.col("session_id").alias("s_stp"))

fact_hourly = (hc.join(hi, key, "full").join(hs, key, "full")
    .withColumn("session_id", F.coalesce("s_cal", "s_int", "s_stp")).drop("s_cal", "s_int", "s_stp")
    .withColumn("avg_intensity", F.round(F.col("total_intensity") / 60, 3))
    .withColumn("activity_date", F.to_date("activity_hour"))
    .withColumn("date_key", date_key("activity_date"))
    .withColumn("hour_of_day", F.hour("activity_hour")))
save(fact_hourly, "fact_hourly_activity")

# COMMAND ----------
# MAGIC %md ## Aggregates for the dashboard (aggregations + window functions)

# COMMAND ----------

fact = spark.table(f"{CATALOG}.gold.fact_daily_activity")
worn = fact.filter(~F.col("non_wear_day"))

# --- Q2. daily trends: rolling 7-day avg, running total, daily rank among participants ----------
day_secs = F.col("activity_date").cast("timestamp").cast("long")
w_roll7 = Window.partitionBy("participant_id").orderBy(day_secs).rangeBetween(-6 * 86400, 0)  # calendar-day window
w_cum = Window.partitionBy("participant_id").orderBy("activity_date").rowsBetween(Window.unboundedPreceding, Window.currentRow)
w_rank = Window.partitionBy("activity_date").orderBy(F.col("total_steps").desc())

agg_daily_trends = (worn.select("participant_id", "activity_date", "date_key", "total_steps", "calories", "very_active_minutes")
    .withColumn("steps_7d_avg", F.round(F.avg("total_steps").over(w_roll7), 1))
    .withColumn("cumulative_steps", F.sum("total_steps").over(w_cum))
    .withColumn("daily_step_rank", F.rank().over(w_rank)))
save(agg_daily_trends, "agg_daily_trends")

# --- Q2. weekly activity with week-over-week change (lag) --------------------------------------
w_week = Window.partitionBy("participant_id").orderBy("week_start")
agg_weekly = (worn.withColumn("week_start", F.date_trunc("week", "activity_date").cast("date"))
    .groupBy("participant_id", "week_start")
    .agg(F.count("*").alias("days_worn"), F.round(F.avg("total_steps"), 0).alias("avg_daily_steps"))
    .withColumn("prev_week_avg_steps", F.lag("avg_daily_steps").over(w_week))
    .withColumn("wow_change_pct",
                F.round(100 * (F.col("avg_daily_steps") - F.col("prev_week_avg_steps"))
                        / F.expr("nullif(prev_week_avg_steps, 0)"), 1)))
save(agg_weekly, "agg_weekly_activity")

# --- Q1. participant summary: engagement tier via ntile, rank via dense_rank --------------------
w_tier = Window.orderBy(F.col("avg_daily_steps").desc())
agg_participant = (fact.groupBy("participant_id").agg(
        F.count("*").alias("days_recorded"),
        F.sum(F.col("non_wear_day").cast("int")).alias("non_wear_days"),
        F.round(F.avg(F.when(~F.col("non_wear_day"), F.col("total_steps"))), 0).alias("avg_daily_steps"),
        F.round(F.avg(F.when(~F.col("non_wear_day"), F.col("calories"))), 0).alias("avg_daily_calories"),
        F.round(F.avg("total_minutes_asleep") / 60, 2).alias("avg_sleep_hours"),
        F.round(F.avg("resting_hr"), 1).alias("avg_resting_hr"))
    .withColumn("non_wear_pct", F.round(100 * F.col("non_wear_days") / F.col("days_recorded"), 1))
    .withColumn("activity_quartile", F.ntile(4).over(w_tier))          # 1 = most active
    .withColumn("step_rank", F.dense_rank().over(w_tier))
    .withColumn("engagement_segment",
                F.when(F.col("non_wear_pct") >= 25, "Low wear")
                 .when(F.col("activity_quartile") == 1, "High activity")
                 .when(F.col("activity_quartile") == 4, "Low activity")
                 .otherwise("Moderate")))
save(agg_participant, "agg_participant_summary")

# --- Q3. weekday + hour-of-day profiles ----------------------------------------------------------
dd = spark.table(f"{CATALOG}.gold.dim_date").select("date_key", "day_of_week_iso", "day_name", "is_weekend")

agg_weekday = (worn.join(dd, "date_key")
    .groupBy("day_of_week_iso", "day_name")
    .agg(F.countDistinct("participant_id").alias("participants"),
         F.round(F.avg("total_steps"), 0).alias("avg_steps"),
         F.round(F.avg("calories"), 0).alias("avg_calories"),
         F.round(F.avg("very_active_minutes"), 1).alias("avg_very_active_min"),
         F.round(F.avg("total_minutes_asleep") / 60, 2).alias("avg_sleep_hours"))
    .orderBy("day_of_week_iso"))
save(agg_weekday, "agg_weekday_pattern")

hourly = spark.table(f"{CATALOG}.gold.fact_hourly_activity")
agg_hourly = (hourly.join(dd, "date_key")
    .groupBy("hour_of_day", "is_weekend")
    .agg(F.round(F.avg("step_total"), 1).alias("avg_steps"),
         F.round(F.avg("calories"), 1).alias("avg_calories"),
         F.round(F.avg("avg_intensity"), 3).alias("avg_intensity"))
    .orderBy("is_weekend", "hour_of_day"))
save(agg_hourly, "agg_hourly_profile")

# --- Q4. sleep vs next-day activity (lead) ---------------------------------------------------------
w_next = Window.partitionBy("participant_id").orderBy("activity_date")
paired = (worn.filter(F.col("total_minutes_asleep").isNotNull())
    .withColumn("next_date", F.lead("activity_date").over(w_next))
    .withColumn("next_day_steps", F.lead("total_steps").over(w_next))
    .withColumn("next_day_very_active_min", F.lead("very_active_minutes").over(w_next))
    .filter(F.datediff("next_date", "activity_date") == 1))               # consecutive days only

bucket = (F.when(F.col("total_minutes_asleep") < 360, "< 6 h")
           .when(F.col("total_minutes_asleep") < 420, "6-7 h")
           .when(F.col("total_minutes_asleep") < 480, "7-8 h")
           .otherwise("8+ h"))
order = (F.when(F.col("total_minutes_asleep") < 360, 1).when(F.col("total_minutes_asleep") < 420, 2)
          .when(F.col("total_minutes_asleep") < 480, 3).otherwise(4))

agg_sleep = (paired.withColumn("sleep_bucket", bucket).withColumn("bucket_order", order)
    .groupBy("bucket_order", "sleep_bucket")
    .agg(F.count("*").alias("nights"),
         F.round(F.avg("next_day_steps"), 0).alias("avg_next_day_steps"),
         F.round(F.avg("next_day_very_active_min"), 1).alias("avg_next_day_very_active_min"))
    .orderBy("bucket_order"))
save(agg_sleep, "agg_sleep_next_day")

# --- Q5. weight progress per participant -----------------------------------------------------------
agg_weight = (S("weightloginfo").groupBy("participant_id").agg(
        F.count("*").alias("weigh_ins"),
        F.min("log_time").alias("first_log"),
        F.max("log_time").alias("last_log"),
        F.round(F.min_by("weight_kg", "log_time"), 1).alias("first_weight_kg"),
        F.round(F.max_by("weight_kg", "log_time"), 1).alias("last_weight_kg"),
        F.round(F.max_by("bmi", "log_time"), 1).alias("last_bmi"),
        F.round(F.avg(F.col("is_manual_report").cast("int")), 2).alias("share_manual_entries"))
    .withColumn("weight_change_kg", F.round(F.col("last_weight_kg") - F.col("first_weight_kg"), 1)))
save(agg_weight, "agg_weight_progress")

# COMMAND ----------

# Referential-integrity spot checks on the star schema
orphans = (fact.join(spark.table(f"{CATALOG}.gold.dim_date"), "date_key", "left_anti").count()
           + fact.join(spark.table(f"{CATALOG}.gold.dim_participant"), "participant_id", "left_anti").count())
assert orphans == 0, f"{orphans} fact rows have no matching dimension row"
print("Gold build complete; no orphan fact rows.")