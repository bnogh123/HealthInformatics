"""Fitbit wellness-program dashboard (Streamlit).

Reads the Gold layer of the lakehouse (workspace.gold.*) through a Databricks SQL warehouse.
Without Databricks credentials it falls back to the CSV snapshots in BI/sample_data/.

Run:  streamlit run BI/app.py
"""
import altair as alt
import pandas as pd
import streamlit as st

import db

BLUE, ORANGE = "#257de0", "#f47230"          # validated categorical slots 1-2 (see README)
SERIES = [BLUE, ORANGE, "#00b894"]            # slots 1-3 (first three validate for all-pairs use)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

st.set_page_config(page_title="Fitbit Wellness Insights", page_icon=":bar_chart:", layout="wide")


# ---- data ------------------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Loading Gold tables...")
def load(live: bool) -> dict[str, pd.DataFrame]:
    tables = {t: db.load_table(t, live) for t in db.GOLD_TABLES}
    for name, t in tables.items():
        t = t.drop(columns=["_gold_loaded_at"], errors="ignore")
        if "participant_id" in t:
            t["participant_id"] = t["participant_id"].astype(str)   # IDs are labels, not numbers
        tables[name] = t
    tables["agg_daily_trends"]["activity_date"] = pd.to_datetime(tables["agg_daily_trends"]["activity_date"])
    tables["agg_weekly_activity"]["week_start"] = pd.to_datetime(tables["agg_weekly_activity"]["week_start"])
    return tables


live = db.databricks_configured()
try:
    T = load(live)
except Exception as exc:   # warehouse stopped, bad token, ... -> keep the app usable
    if live:
        st.warning(f"Could not reach Databricks ({type(exc).__name__}); showing the saved sample data instead.")
        live = False
        T = load(False)
    else:
        raise

summary = T["agg_participant_summary"]
daily = T["agg_daily_trends"]
weekly = T["agg_weekly_activity"]
weekday = T["agg_weekday_pattern"]
hourly = T["agg_hourly_profile"]
sleep = T["agg_sleep_next_day"]
weight = T["agg_weight_progress"]


def style(chart, height=300):
    return (chart.properties(height=height)
            .configure_axis(gridColor="#8884", domainColor="#8886", labelFontSize=12, titleFontSize=12)
            .configure_view(strokeWidth=0)
            .configure_legend(orient="top", title=None, labelFontSize=12))


def show(chart, df, caption=None):
    st.altair_chart(chart, width="stretch")
    if caption:
        st.caption(caption)
    with st.expander("Table view"):
        st.dataframe(df, width="stretch", hide_index=True)


# ---- header + sidebar --------------------------------------------------------------------------
st.title("Fitbit Wellness Insights")
st.caption("Fitbit Fitness Tracker data (Kaggle, 35 participants, 12 Mar - 12 May 2016) | "
           "Gold layer of the Databricks lakehouse | for the wellness-program manager")

with st.sidebar:
    st.header("Data source")
    st.write("Databricks SQL warehouse (live)" if live else "Saved sample data (offline)")
    if st.button("Refresh data"):
        st.cache_data.clear()
        st.rerun()
    st.header("Filters")
    segments = st.multiselect("Engagement segment", sorted(summary["engagement_segment"].unique()),
                              default=sorted(summary["engagement_segment"].unique()))

view = summary[summary["engagement_segment"].isin(segments)]
if view.empty:
    st.info("Select at least one engagement segment.")
    st.stop()

# ---- headline numbers -----------------------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Participants", f"{len(view):,}")
k2.metric("Avg daily steps", f"{view['avg_daily_steps'].mean():,.0f}")
k3.metric("Avg sleep (h/night)", f"{view['avg_sleep_hours'].mean():.1f}",
          help="Only participants who logged sleep are counted.")
k4.metric("Days with no wear", f"{view['non_wear_pct'].mean():.1f}%")

tabs = st.tabs(["1. Engagement", "2. Trends", "3. Timing", "4. Sleep", "5. Weight"])

# ---- Q1 engagement ----------------------------------------------------------------------------
with tabs[0]:
    st.subheader("Who is engaged and who is not?")
    seg_counts = (view.groupby("engagement_segment").agg(participants=("participant_id", "count"),
                                                         avg_daily_steps=("avg_daily_steps", "mean"),
                                                         non_wear_pct=("non_wear_pct", "mean"))
                  .round(1).reset_index().sort_values("participants", ascending=False))
    a, b = st.columns(2)
    with a:
        st.markdown("**Participants per engagement segment**")
        c = alt.Chart(seg_counts).mark_bar(color=BLUE, cornerRadiusEnd=4, size=26).encode(
            y=alt.Y("engagement_segment:N", sort="-x", title=None),
            x=alt.X("participants:Q", title="Participants"),
            tooltip=["engagement_segment", "participants", "avg_daily_steps", "non_wear_pct"])
        show(style(c, 220), seg_counts,
             "Segments: Low wear = device not worn on 25% or more of days; the rest are quartiles of average daily steps.")
    with b:
        st.markdown("**Average daily steps per participant**")
        ranked = view.sort_values("avg_daily_steps", ascending=False)
        c = alt.Chart(ranked).mark_bar(color=BLUE, cornerRadiusEnd=3).encode(
            x=alt.X("participant_id:N", sort=None, title="Participant (pseudonymous ID)",
                    axis=alt.Axis(labels=False, ticks=False)),
            y=alt.Y("avg_daily_steps:Q", title="Steps per day"),
            tooltip=["participant_id", "avg_daily_steps", "avg_daily_calories", "avg_sleep_hours",
                     "non_wear_pct", "engagement_segment"])
        show(style(c, 220), ranked[["participant_id", "avg_daily_steps", "non_wear_pct", "engagement_segment"]])

# ---- Q2 trends ----------------------------------------------------------------------------------
with tabs[1]:
    st.subheader("Is activity trending up or down for each person?")
    options = view.sort_values("avg_daily_steps", ascending=False)["participant_id"].tolist()
    chosen = st.multiselect("Participants (up to 3)", options, default=options[:1], max_selections=3)
    if chosen:
        d = daily[daily["participant_id"].isin(chosen)]
        colors = alt.Scale(domain=chosen, range=SERIES[:len(chosen)])
        st.markdown("**7-day rolling average of daily steps**")
        c = alt.Chart(d).mark_line(strokeWidth=2).encode(
            x=alt.X("activity_date:T", title=None),
            y=alt.Y("steps_7d_avg:Q", title="Steps per day (7-day average)"),
            color=alt.Color("participant_id:N", scale=colors, legend=alt.Legend(title=None)),
            tooltip=["participant_id", alt.Tooltip("activity_date:T"), "total_steps", "steps_7d_avg"])
        show(style(c), d[["participant_id", "activity_date", "total_steps", "steps_7d_avg",
                          "cumulative_steps", "daily_step_rank"]],
             "Days when the device was not worn are excluded.")

        w = weekly[weekly["participant_id"].isin(chosen)].dropna(subset=["wow_change_pct"])
        st.markdown("**Week-over-week change in average daily steps**")
        c = alt.Chart(w).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("week_start:T", title=None),
            xOffset="participant_id:N",
            y=alt.Y("wow_change_pct:Q", title="Change vs previous week (%)"),
            color=alt.Color("participant_id:N", scale=colors, legend=alt.Legend(title=None)),
            tooltip=["participant_id", alt.Tooltip("week_start:T"), "avg_daily_steps",
                     "prev_week_avg_steps", "wow_change_pct", "days_worn"])
        show(style(c, 240), w)

# ---- Q3 timing ----------------------------------------------------------------------------------
with tabs[2]:
    st.subheader("Which days and hours should challenges and nudges target?")
    a, b = st.columns(2)
    with a:
        st.markdown("**Average steps by day of week**")
        c = alt.Chart(weekday).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
            x=alt.X("day_name:N", sort=DAYS, title=None),
            y=alt.Y("avg_steps:Q", title="Average daily steps"),
            tooltip=["day_name", "avg_steps", "avg_very_active_min", "avg_calories", "participants"])
        low = weekday.sort_values("avg_steps").iloc[0]
        show(style(c, 280), weekday,
             f"Lowest day: {low['day_name']} ({low['avg_steps']:,.0f} steps on average).")
    with b:
        st.markdown("**Average steps by hour of day**")
        h = hourly.assign(day_type=hourly["is_weekend"].astype(str).str.lower().map(
            {"true": "Weekend", "false": "Weekday"}))
        c = alt.Chart(h).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=40)).encode(
            x=alt.X("hour_of_day:Q", title="Hour of day (0-23)", scale=alt.Scale(domain=[0, 23])),
            y=alt.Y("avg_steps:Q", title="Average steps in that hour"),
            color=alt.Color("day_type:N", scale=alt.Scale(domain=["Weekday", "Weekend"], range=[BLUE, ORANGE]),
                            legend=alt.Legend(title=None)),
            tooltip=["day_type", "hour_of_day", "avg_steps", "avg_calories", "avg_intensity"])
        peak = h.loc[h["avg_steps"].idxmax()]
        show(style(c, 280), h,
             f"Busiest hour: {int(peak['hour_of_day']):02d}:00 on {peak['day_type'].lower()}s.")

# ---- Q4 sleep -----------------------------------------------------------------------------------
with tabs[3]:
    st.subheader("Does a poor night's sleep reduce next-day activity?")
    c = alt.Chart(sleep).mark_bar(color=BLUE, cornerRadiusEnd=4, size=60).encode(
        x=alt.X("sleep_bucket:N", sort=alt.SortField("bucket_order"), title="Hours asleep"),
        y=alt.Y("avg_next_day_steps:Q", title="Average steps the next day"),
        tooltip=["sleep_bucket", "nights", "avg_next_day_steps", "avg_next_day_very_active_min"])
    spread = sleep["avg_next_day_steps"].max() - sleep["avg_next_day_steps"].min()
    show(style(c, 300), sleep,
         f"Nights per group: {', '.join(f'{r.sleep_bucket} = {r.nights}' for r in sleep.itertuples())}. "
         f"The groups differ by {spread:,.0f} steps at most; with this few nights, treat that as a hint, not proof.")

# ---- Q5 weight ----------------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Is weight changing for those who log it?")
    wt = weight.sort_values("weight_change_kg")
    c = alt.Chart(wt).mark_bar(color=BLUE, cornerRadiusEnd=3).encode(
        y=alt.Y("participant_id:N", sort=None, title="Participant (pseudonymous ID)"),
        x=alt.X("weight_change_kg:Q", title="Change from first to last weigh-in (kg)"),
        tooltip=["participant_id", "weigh_ins", "first_weight_kg", "last_weight_kg",
                 "weight_change_kg", "last_bmi"])
    only_one = int((weight["weigh_ins"] == 1).sum())
    show(style(c, 40 + 26 * len(wt)), wt,
         f"Only {len(weight)} of 35 participants logged weight, and {only_one} of them logged it once "
         "(their change is zero by construction).")

st.divider()
st.caption("Pipeline: Kaggle -> Python ingestion/cleaning -> Cloud SQL (MySQL) -> Databricks Bronze/Silver/Gold -> this app.")
