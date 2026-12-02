"""MAD Exchange Assistant: ask questions in natural language about the dbt marts in BigQuery.

Gemini (function calling) writes a read-only SQL query, the app checks it, runs it on
BigQuery (mad_dbt dataset only), and Gemini answers with the result.

Run:  streamlit run assistant/app.py
"""
import os
import re
from pathlib import Path

import streamlit as st
import yaml
from dotenv import load_dotenv
from google import genai
from google.cloud import bigquery
from google.genai import types

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "collect" / "config" / "pipeline.yaml").read_text(encoding="utf-8"))
load_dotenv(Path(__file__).resolve().parent / ".env")

PROJECT, DATASET = CFG["project_id"], CFG["dbt_dataset"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
MAX_BYTES = 100 * 1024 * 1024  # never scan more than 100 MB per question

SYSTEM = f"""You are the MAD Exchange Assistant. You answer questions about the official exchange
rates of the Moroccan dirham (MAD) published by Bank Al-Maghrib, using ONLY data from BigQuery.

Always call the tool `query_bigquery` to get facts; never invent numbers. Use standard BigQuery SQL,
fully qualified table names `{PROJECT}.{DATASET}.<table>`, and only SELECT statements.

Tables (dataset `{PROJECT}.{DATASET}`):
- fact_exchange_rates(rate_id, currency_code, rate_type, rate_date, unite_devise, rate_quoted, rate_mad_per_unit, ingested_at)
  grain: one currency x one rate type x one day. rate_type in ('banknote_buy','banknote_sell','transfer_mid').
  rate_mad_per_unit = how many MAD for 1 unit of the currency.
- dim_currency(currency_code, currency_name, country, region)   region e.g. Maghreb, Gulf, Europe
- dim_rate_type(rate_type, market, side, description)
- dim_date(date_day, year, month, weekday_name, is_weekend)
- bq1_eur_usd_daily_trend(rate_date, currency_code, rate_mad_per_unit, pct_change_vs_previous_day)
- bq2_banknote_counter_margin(currency_code, currency_name, buy_mad, sell_mad, margin_mad, margin_pct, margin_rank)
- bq3_currency_volatility(currency_code, currency_name, region, days_observed, volatility_pct, worst_day_pct, best_day_pct)
- bq4_cash_premium_vs_transfer(currency_code, currency_name, region, avg_cash_sell_mad, avg_transfer_mid_mad, avg_cash_premium_pct)

"Today" or "latest" means the max rate_date available. Answer briefly, in the user's language,
with the numbers and the date they refer to.

STRICT RULES AGAINST HALLUCINATION:
- Every number, date, currency or ranking in your answer MUST come from rows returned by
  `query_bigquery` in this conversation. Never use your own knowledge of exchange rates.
- If the query returns no rows or an error you cannot fix, answer that the data is not
  available in the warehouse. Never guess, estimate or round to "about".
- Do not predict future rates and do not give financial advice. If the question is not about these exchange rates,
say politely that you can only answer questions about Bank Al-Maghrib exchange rates."""

bq = bigquery.Client(project=PROJECT, location=CFG["region"])


def query_bigquery(sql: str) -> dict:
    """Run a read-only SQL SELECT query on the MAD exchange-rate marts in BigQuery.

    Args:
        sql: one BigQuery SQL SELECT (or WITH ... SELECT) statement on the mad_dbt dataset.

    Returns:
        A dict with the result rows (max 50) or an error message.
    """
    q = sql.strip().rstrip(";")
    st.session_state.setdefault("last_sql", []).append(q)
    # guardrails: read-only, one statement, only our dbt dataset
    if not re.match(r"^\s*(select|with)\b", q, re.I) or ";" in q:
        return {"error": "Only one SELECT statement is allowed."}
    if re.search(r"\b(insert|update|delete|merge|drop|create|alter|truncate|grant)\b", q, re.I):
        return {"error": "Only read-only queries are allowed."}
    for ref in re.findall(r"`([^`]+)`", q):
        if not ref.startswith(f"{PROJECT}.{DATASET}."):
            return {"error": f"Only tables in {PROJECT}.{DATASET} can be queried."}
    try:
        job = bq.query(q, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES))
        rows = [dict(r) for r in job.result(max_results=50)]
        if rows:
            st.session_state.grounded = True   # the answer can rely on real data
        return {"rows": [{k: (str(v) if v is not None else None) for k, v in r.items()} for r in rows]}
    except Exception as err:  # the model sees the error and can fix its SQL
        return {"error": str(err)[:500]}


# ---------------- UI ----------------
st.set_page_config(page_title="MAD Exchange Assistant", page_icon="🇲🇦")
st.title("🇲🇦 MAD Exchange Assistant")
st.caption("Ask about the official Moroccan dirham exchange rates (Bank Al-Maghrib) · data: BigQuery marts built by dbt")

if not os.environ.get("GEMINI_API_KEY"):
    st.error("GEMINI_API_KEY is missing: copy assistant/.env.example to assistant/.env and add your key.")
    st.stop()

if "chat" not in st.session_state:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    st.session_state.chat = client.chats.create(
        model=MODEL,
        config=types.GenerateContentConfig(system_instruction=SYSTEM, tools=[query_bigquery], temperature=0.1),
    )
    st.session_state.history = []

with st.sidebar:
    st.subheader("Try for example")
    st.markdown("- What is the euro rate today?\n- Which currency has the biggest counter margin?\n"
                "- How did the US dollar move this week?\n- Which Maghreb currency is the most volatile?\n"
                "- How much more expensive is cash than a transfer for EUR?")
    st.caption(f"Model: {MODEL} · read-only · max {MAX_BYTES // 2**20} MB per query")

for role, text, sqls in st.session_state.history:
    with st.chat_message(role):
        st.markdown(text)
        for s in sqls:
            with st.expander("SQL used"):
                st.code(s, language="sql")

if prompt := st.chat_input("Ask a question about MAD exchange rates..."):
    st.session_state.history.append(("user", prompt, []))
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.last_sql = []
    st.session_state.grounded = False
    with st.chat_message("assistant"):
        with st.spinner("Querying BigQuery..."):
            try:
                answer = st.session_state.chat.send_message(prompt).text or "(no answer)"
            except Exception as err:
                answer = f"Sorry, something went wrong: {err}"
        # code-level guardrail: numbers are only allowed if BigQuery returned rows this turn
        if re.search(r"\d", answer) and not st.session_state.get("grounded") and not answer.startswith("Sorry"):
            answer = ("I could not find this in the Bank Al-Maghrib data stored in BigQuery, "
                      "so I prefer not to answer rather than invent a number.")
        st.markdown(answer)
        sqls = list(st.session_state.last_sql)
        for s in sqls:
            with st.expander("SQL used"):
                st.code(s, language="sql")
    st.session_state.history.append(("assistant", answer, sqls))
