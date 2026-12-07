"""US Hospital Quality Explorer - Streamlit app on the dbt marts.

Question: do hospitals with higher CMS star ratings also have better patient
experience, faster emergency care and lower death rates?

Reads three dbt mart tables:
  HQ_MARTS.FCT_HOSPITAL_SCORECARD  one row per hospital (main table)
  HQ_MARTS.AGG_STATE_QUALITY       one row per state (map)
  HQ_MARTS.DIM_MEASURE             measure metadata (captions)

Run:
    streamlit run streamlit_app/app.py                       # Snowflake (needs .env)
    DATA_BACKEND=duckdb streamlit run streamlit_app/app.py   # local DuckDB copy
"""
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# ---- palette (light chart surface) -----------------------------------------
BLUE = "#257de0"                       # single-series color
BLUE_RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # sequential
INK_2 = "#666666"
GRID = "#e7e7e7"
STAR_ORDER = ["1", "2", "3", "4", "5"]

st.set_page_config(page_title="US Hospital Quality Explorer", page_icon="🏥", layout="wide")


# ---- data access ------------------------------------------------------------
def _query(sql: str) -> pd.DataFrame:
    backend = os.environ.get("DATA_BACKEND", "snowflake").lower()
    if backend == "duckdb":
        import duckdb
        path = os.environ.get("DUCKDB_PATH", str(ROOT / "data" / "local.duckdb"))
        with duckdb.connect(path, read_only=True) as con:
            df = con.sql(sql).df()
    else:
        import snowflake.connector
        with snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            private_key_file=os.path.expanduser(os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"]),
            role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
            warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
            database=os.environ.get("DBT_DATABASE", "DBT_DB"),
        ) as con:
            df = con.cursor().execute(sql).fetch_pandas_all()
    df.columns = [c.lower() for c in df.columns]
    return df


@st.cache_data(ttl=3600, show_spinner="Loading hospital data...")
def load_data():
    scorecard = _query("select * from hq_marts.fct_hospital_scorecard")
    states = _query("select * from hq_marts.agg_state_quality")
    measures = _query("select measure_id, measure_short_name, measure_name, unit "
                      "from hq_marts.dim_measure where is_key_measure")
    num_cols = scorecard.select_dtypes("number").columns
    scorecard[num_cols] = scorecard[num_cols].astype(float)
    scorecard["star_label"] = scorecard["overall_star_rating"].map(
        lambda s: str(int(s)) if pd.notna(s) else "Not rated")
    return scorecard, states, measures


scorecard, states_df, measures = load_data()


def style(fig, height=360):
    """Recessive axes/grid, system sans, no chart junk."""
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color="#191919", size=13),
        hoverlabel=dict(bgcolor="white", font_size=13),
        showlegend=False,
    )
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2", tickfont_color=INK_2, title_font_color=INK_2)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont_color=INK_2, title_font_color=INK_2)
    return fig


# ---- sidebar filters -------------------------------------------------------
st.sidebar.header("Filters")
all_states = sorted(scorecard["state"].dropna().unique())
sel_states = st.sidebar.multiselect("State", all_states, placeholder="All states")
sel_owner = st.sidebar.multiselect("Ownership", sorted(scorecard["ownership_group"].unique()),
                                   placeholder="All ownership types")
types = sorted(scorecard["hospital_type"].dropna().unique())
sel_types = st.sidebar.multiselect("Hospital type", types, default=["Acute Care Hospitals"],
                                   help="Star ratings mainly cover acute-care hospitals.")
chicago_only = st.sidebar.toggle("Chicago metro area only", value=False)
rated_only = st.sidebar.toggle("Star-rated hospitals only", value=True)

df = scorecard
if sel_states:
    df = df[df["state"].isin(sel_states)]
if sel_owner:
    df = df[df["ownership_group"].isin(sel_owner)]
if sel_types:
    df = df[df["hospital_type"].isin(sel_types)]
if chicago_only:
    df = df[df["is_chicago_area"]]
if rated_only:
    df = df[df["overall_star_rating"].notna()]

st.sidebar.caption(f"Data: CMS Hospital Care Compare (Provider Data Catalog API). "
                   f"Pipeline: API → Snowflake → dbt → Streamlit.")

# ---- header + KPI row ---------------------------------------------------------
st.title("US Hospital Quality Explorer")
st.markdown("**Do hospitals with higher CMS star ratings also deliver a better patient "
            "experience, faster emergency care and lower death rates?**")

if df.empty:
    st.warning("No hospitals match these filters.")
    st.stop()

# national baseline = all US hospitals with the same type / rated-only settings
nat = scorecard[scorecard["hospital_type"].isin(sel_types)] if sel_types else scorecard
if rated_only:
    nat = nat[nat["overall_star_rating"].notna()]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Hospitals", f"{len(df):,}", help="Hospitals matching the filters.")
avg_star, nat_star = df["overall_star_rating"].mean(), nat["overall_star_rating"].mean()
k2.metric("Avg star rating", f"{avg_star:.2f} ★" if pd.notna(avg_star) else "—",
          f"{avg_star - nat_star:+.2f} vs US" if pd.notna(avg_star) else None)
er, nat_er = df["er_median_minutes"].median(), nat["er_median_minutes"].median()
k3.metric("Median ER time", f"{er:.0f} min" if pd.notna(er) else "—",
          f"{er - nat_er:+.0f} min vs US" if pd.notna(er) else None, delta_color="inverse")
rec, nat_rec = df["pct_definitely_recommend"].mean(), nat["pct_definitely_recommend"].mean()
k4.metric("Would definitely recommend", f"{rec:.1f}%" if pd.notna(rec) else "—",
          f"{rec - nat_rec:+.1f} pts vs US" if pd.notna(rec) else None)
st.caption("Deltas compare the filtered hospitals with all US hospitals of the selected type(s).")

tab1, tab2, tab3, tab4 = st.tabs(["⭐ Star rating vs outcomes", "🗺️ By state",
                                  "🏢 By ownership", "🔎 Hospital lookup"])

# ---- tab 1: star rating vs outcomes ------------------------------------------
OUTCOMES = {
    "pct_definitely_recommend": ("Patients who would definitely recommend (%)", True),
    "er_median_minutes": ("Median time in ER (minutes)", False),
    "hospital_wide_death_rate": ("Hospital-wide death rate (%)", False),
    "pct_sepsis_care": ("Patients given appropriate sepsis care (%)", True),
    "death_rate_heart_failure": ("30-day death rate, heart failure (%)", False),
    "patient_safety_index": ("Patient safety composite, PSI 90 (ratio)", False),
}
with tab1:
    rated = df[df["overall_star_rating"].notna()]
    left, right = st.columns(2)
    with left:
        st.subheader("Patient experience by star rating")
        st.caption("Each box shows the spread of hospitals at that star rating. Higher is better.")
        fig = px.box(rated, x="star_label", y="pct_definitely_recommend",
                     category_orders={"star_label": STAR_ORDER}, points=False,
                     labels={"star_label": "CMS overall star rating",
                             "pct_definitely_recommend": "Would definitely recommend (%)"},
                     hover_data={"star_label": False})
        fig.update_traces(marker_color=BLUE, line_width=2, fillcolor="rgba(37,125,224,0.18)")
        st.plotly_chart(style(fig), use_container_width=True)
    with right:
        st.subheader("ER wait time by star rating")
        st.caption("Median minutes a patient spends in the ER (OP-18b). Lower is better.")
        fig = px.box(rated, x="star_label", y="er_median_minutes",
                     category_orders={"star_label": STAR_ORDER}, points=False,
                     labels={"star_label": "CMS overall star rating",
                             "er_median_minutes": "Median time in ER (minutes)"})
        fig.update_traces(marker_color=BLUE, line_width=2, fillcolor="rgba(37,125,224,0.18)")
        st.plotly_chart(style(fig), use_container_width=True)

    st.subheader("Explore any outcome")
    c1, c2 = st.columns([1, 2])
    with c1:
        metric = st.selectbox("Outcome", list(OUTCOMES), format_func=lambda k: OUTCOMES[k][0])
        label, higher_better = OUTCOMES[metric]
        st.caption(("Higher" if higher_better else "Lower") + " is better.")
        summary = (rated.groupby("star_label")[metric]
               .agg(hospitals="count", average="mean", median="median")
               .reindex(STAR_ORDER).round(2))
        st.dataframe(summary, use_container_width=True)
    with c2:
        fig = px.strip(rated, x="star_label", y=metric, category_orders={"star_label": STAR_ORDER},
                       hover_name="facility_name",
                       hover_data={"city": True, "state": True, "star_label": False, metric: ":.1f"},
                       labels={"star_label": "CMS overall star rating", metric: label})
        fig.update_traces(marker=dict(color=BLUE, size=8, opacity=0.35,
                                      line=dict(color="white", width=1)), jitter=0.6)
        means = rated.groupby("star_label")[metric].mean().reindex(STAR_ORDER)
        fig.add_trace(go.Scatter(x=means.index, y=means.values, mode="lines+markers",
                                 line=dict(color="#191919", width=2), marker=dict(size=10),
                                 name="Average", hovertemplate="%{x}★ average: %{y:.2f}<extra></extra>"))
        st.plotly_chart(style(fig, 400), use_container_width=True)
        st.caption("Dots are hospitals (hover for name); the black line is the average per star rating.")

# ---- tab 2: state map --------------------------------------------------------
STATE_METRICS = {
    "avg_star_rating": "Average star rating",
    "pct_4_5_star": "Share of hospitals rated 4-5 stars",
    "avg_pct_definitely_recommend": "Would definitely recommend (%)",
    "median_er_minutes": "Median ER time (minutes)",
    "avg_hospital_wide_death_rate": "Hospital-wide death rate (%)",
}
with tab2:
    st.subheader("Hospital quality by state")
    by_state = (df.groupby("state").agg(
        hospitals=("facility_id", "count"),
        avg_star_rating=("overall_star_rating", "mean"),
        pct_4_5_star=("overall_star_rating", lambda s: (s >= 4).sum() / s.notna().sum() if s.notna().any() else None),
        avg_pct_definitely_recommend=("pct_definitely_recommend", "mean"),
        median_er_minutes=("er_median_minutes", "median"),
        avg_hospital_wide_death_rate=("hospital_wide_death_rate", "mean"),
    ).reset_index())
    m = st.selectbox("Color states by", list(STATE_METRICS), format_func=STATE_METRICS.get)
    fig = px.choropleth(by_state, locations="state", locationmode="USA-states", scope="usa",
                        color=m, color_continuous_scale=BLUE_RAMP, hover_name="state",
                        hover_data={"hospitals": True, m: ":.2f", "state": False},
                        labels={m: STATE_METRICS[m], "hospitals": "Hospitals"})
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=0, b=0),
                      coloraxis_colorbar=dict(title=None, thickness=12),
                      geo=dict(bgcolor="white", lakecolor="white"))
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Darker = higher value. For ER time and death rate, lower is better. "
               "Uses the sidebar filters; states with no matching hospitals are blank.")
    with st.expander("State table"):
        st.dataframe(by_state.sort_values(m, ascending=False).round(2), use_container_width=True,
                     hide_index=True)

# ---- tab 3: ownership + Chicago -------------------------------------------------
with tab3:
    l, r = st.columns(2)
    with l:
        st.subheader("Average star rating by ownership")
        own = (df.groupby("ownership_group")
               .agg(avg_star=("overall_star_rating", "mean"), hospitals=("facility_id", "count"))
               .reset_index().sort_values("avg_star"))
        fig = px.bar(own, x="avg_star", y="ownership_group", orientation="h", text="avg_star",
                     hover_data={"hospitals": True},
                     labels={"avg_star": "Average star rating", "ownership_group": ""})
        fig.update_traces(marker_color=BLUE, texttemplate="%{text:.2f}", textposition="outside",
                          cliponaxis=False, marker_cornerradius=4)
        fig.update_xaxes(range=[0, 5])
        st.plotly_chart(style(fig, 300), use_container_width=True)
    with r:
        st.subheader("Chicago vs Illinois vs US")
        groups = {
            "Chicago metro": scorecard[scorecard["is_chicago_area"]],
            "Rest of Illinois": scorecard[(scorecard["state"] == "IL") & ~scorecard["is_chicago_area"]],
            "United States": scorecard,
        }
        rows = []
        for name, g in groups.items():
            g = g[g["hospital_type"].isin(sel_types)] if sel_types else g
            rows.append({"Area": name, "Hospitals": len(g),
                         "Avg stars": g["overall_star_rating"].mean(),
                         "Recommend %": g["pct_definitely_recommend"].mean(),
                         "ER minutes (median)": g["er_median_minutes"].median(),
                         "Death rate %": g["hospital_wide_death_rate"].mean()})
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, use_container_width=True)
        st.caption("Ignores the state/ownership filters so the three areas are always comparable.")

# ---- tab 4: lookup -----------------------------------------------------------
with tab4:
    st.subheader("Find a hospital")
    q = st.text_input("Search by hospital name or city", placeholder="e.g. Northwestern, Evanston")
    show = df
    if q:
        mask = (df["facility_name"].str.contains(q, case=False, na=False)
                | df["city"].str.contains(q, case=False, na=False))
        show = df[mask]
    cols = {"facility_name": "Hospital", "city": "City", "state": "State",
            "ownership_group": "Ownership", "overall_star_rating": "Stars",
            "pct_definitely_recommend": "Recommend %", "er_median_minutes": "ER min",
            "hospital_wide_death_rate": "Death rate %", "pct_sepsis_care": "Sepsis care %"}
    st.dataframe(show[list(cols)].rename(columns=cols).sort_values("Stars", ascending=False),
                 hide_index=True, use_container_width=True, height=420,
                 column_config={"Stars": st.column_config.NumberColumn(format="%d ★")})
    st.caption(f"{len(show):,} hospitals. Missing values = not reported to CMS.")
