import os
import streamlit as st
from snowflake.snowpark import Session
import requests


st.title("❄️ Snowflake + Grok NLP → SQL Query App (Schema-Aware Version)")

# --------------------------------------------
# 1️⃣ Create Snowflake session
# --------------------------------------------
@st.cache_resource
def create_session():
    return Session.builder.configs(st.secrets.snowflake).create()

session = create_session()
st.success("✅ Connected to Snowflake")

# --------------------------------------------
# 2️⃣ Helper: Fetch schema dynamically
# --------------------------------------------
def get_table_schema(table_name: str) -> str:
    """Fetch column names and data types from a Snowflake table safely."""
    try:
        results = session.sql(f"DESC TABLE {table_name}").collect()
        schema = []
        for row in results:
            # row is a Snowflake Row object with named attributes
            if hasattr(row, "kind") and row.kind == "COLUMN":
                schema.append(f"{row.name} ({row.type})")
            elif not hasattr(row, "kind"):
                # fallback: some Snowflake versions omit 'kind'
                if hasattr(row, "name") and hasattr(row, "type"):
                    schema.append(f"{row.name} ({row.type})")
        return ", ".join(schema)
    except Exception as e:
        st.error(f"❌ Error fetching schema: {e}")
        return ""


# --------------------------------------------
# 3️⃣ Grok function with schema awareness
# --------------------------------------------
def generate_sql_with_grok(nlp_query: str, table_name: str) -> str:
    # Fetch schema from Snowflake
    schema_info = get_table_schema(table_name)
    if not schema_info:
        st.error("⚠️ Unable to retrieve schema. Cannot generate SQL.")
        return ""

    prompt = f"""
You are an expert data analyst who writes valid Snowflake SQL queries.
Use only the table `{table_name}` and the columns listed below.

Table schema:
{schema_info}

Task:
Convert the following question into a valid Snowflake SQL query that follows this schema.

Question: {nlp_query}

SQL:
"""

    url = "https://api.x.ai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {st.secrets.grok.grok_api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": st.secrets.grok.model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0
    }

    # Call Grok API
    resp = requests.post(url, json=payload, headers=headers)
    resp.raise_for_status()
    result = resp.json()

    # Extract SQL
    sql_query = result["choices"][0]["message"]["content"].strip()

    # Remove Markdown formatting if present
    if sql_query.startswith("```"):
        parts = sql_query.split("```")
        sql_query = parts[1] if len(parts) > 1 else sql_query
        if sql_query.lower().startswith("sql"):
            sql_query = sql_query[3:]
        sql_query = sql_query.strip()

    return sql_query


# --------------------------------------------
# 4️⃣ Execute SQL safely
# --------------------------------------------
def run_sql(query: str):
    try:
        st.info("🔍 Running the following SQL on Snowflake:")
        st.code(query, language="sql")
        df = session.sql(query).to_pandas()
        return df
    except Exception as e:
        st.error(f"❌ Error running query: {e}")
        return None


# --------------------------------------------
# 5️⃣ Streamlit UI
# --------------------------------------------
st.header("Ask your data a question")

# Choose or specify table
table_name = st.text_input(
    "Enter table name (default below):",
    value="PRD.ANALYTICS.MART_BANKS_SEMANTIC"
)

# Show table schema
if table_name:
    schema_text = get_table_schema(table_name)
    if schema_text:
        st.caption(f"📊 **Schema detected:** {schema_text}")

nlp_query = st.text_input("Enter your question (e.g., 'Show top 10 banks by revenue')")

if nlp_query:
    with st.spinner("🤖 Generating SQL using Grok and querying Snowflake..."):
        sql_query = generate_sql_with_grok(nlp_query, table_name)
        if sql_query:
            df = run_sql(sql_query)
            if df is not None and not df.empty:
                st.success("✅ Query executed successfully!")
                st.dataframe(df)
            else:
                st.warning("⚠️ No results found or query returned an empty dataset.")
