# Video walkthrough script (target 2:30, hard limit 3:00)

Screens to have open, in order: the README on GitHub, the Snowflake worksheet with
`snowflake/02_verify.sql`, a terminal in `dbt/hospital_quality`, the Airflow UI
(graph view), and the Streamlit app.

---

**0:00–0:20 | Intro (README on screen)**
> "Hi, I'm Yihao. My project asks whether hospitals with higher CMS star ratings
> also give patients a better experience, faster emergency care and lower death
> rates. I built an end-to-end ELT pipeline on public CMS Hospital Care Compare
> data: Python and the CMS API for extraction, Snowflake for storage, dbt for
> transformation, Streamlit for the app and Airflow for orchestration."

**0:20–0:45 | Extract + load (show `extract/`, then Snowflake RAW tables)**
> "The extractor pages through four CMS datasets: hospital info, patient surveys,
> timely care like ER wait times, and complications and deaths. That's about
> 334 thousand rows, and they all join on the hospital ID. The same code is also
> packaged as a Fivetran Connector SDK connector. Raw data lands untouched as text
> in Snowflake's RAW database, so every cleaning step happens in dbt."

**0:45–1:15 | dbt (show lineage graph from `dbt docs serve`, then `dbt build` output)**
> "In dbt, four staging views clean the data. CMS writes missing values as words
> like 'Not Available', so I turn those into nulls and cast scores to numbers. An
> intermediate model stacks all the measures, and the marts form a small star
> schema: a hospital dimension, a measure dimension driven by a seed file that
> records whether higher is better for each measure, a hospital-by-measure fact
> table compared to the national average, and a one-row-per-hospital scorecard
> that feeds the app. `dbt build` runs 10 models and 46 tests, including
> relationships, accepted values and ranges."

**1:15–1:35 | Airflow (graph view of a successful run)**
> "For extra credit, an Airflow DAG runs weekly. It loads the four tables in
> parallel, runs `dbt build`, then queries Snowflake for row counts and fails if
> any table is empty."

**1:35–2:30 | Streamlit demo**
> "Here's the app. The sidebar filters by state, ownership and hospital type, and
> the KPI row compares the selection to the US.
> *(First tab)* The answer to my question: patient experience climbs steadily
> with stars. At 1-star hospitals the median share of patients who'd definitely
> recommend is 57%, and at 5-star hospitals it's 78%. Death rates also fall. But ER
> wait time is flat, about 172 to 174 minutes at every rating, so the star rating
> tells you little about ER speed.
> *(Explore any outcome)* I can switch to any outcome and hover over individual hospitals.
> *(Map)* By state, the Upper Midwest and Mountain West rate highest.
> *(Ownership)* Non-profits average about half a star more than for-profits. And
> Chicago-area hospitals out-rate the rest of Illinois.
> *(Lookup)* Finally, you can search for any hospital."

**2:30–2:45 | Close**
> "Everything is in the GitHub repo with setup steps, tests and documentation.
> Thanks for watching."
