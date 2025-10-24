import os
import streamlit as st
from snowflake.snowpark import Session
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_xai import ChatXAI  
from dotenv import load_dotenv


# Load environment variables
load_dotenv(override=True)
grok_api_key = os.getenv("GROK_API_KEY")
langsmith_api = os.getenv("LANGSMITH_API_KEY")

st.title("❄️ LangChain + Snowflake NLP → SQL R&D App")

# -------------------------
# 1️⃣ Snowflake Session
# -------------------------
@st.cache_resource
def create_session():
    return Session.builder.configs(st.secrets.snowflake).create()

session = create_session()
st.success("✅ Connected to Snowflake")

# -------------------------
# 2️⃣ Schema Loader
# -------------------------
def get_table_schema(table_name: str) -> str:
    """Fetch column names and types from Snowflake safely."""
    try:
        results = session.sql(f"DESC TABLE {table_name}").collect()
        schema = []
        for row in results:
            if hasattr(row, "kind") and row.kind == "COLUMN":
                schema.append(f"{row.name} ({row.type})")
            elif not hasattr(row, "kind") and hasattr(row, "name") and hasattr(row, "type"):
                schema.append(f"{row.name} ({row.type})")
        return ", ".join(schema)
    except Exception as e:
        st.error(f"❌ Error fetching schema: {e}")
        return ""

# -------------------------
# 3️⃣ LangChain Prompt
# -------------------------
prompt_template = """
You are an expert Data Engineer. Convert the following natural language question into a valid Snowflake SQL query.
Use only the table {table_name} with these columns: {schema}.

Question: {nlp_query}

SQL:
"""

prompt = PromptTemplate(
    input_variables=["nlp_query", "table_name", "schema"],
    template=prompt_template
)

# -------------------------
# 4️⃣ LLM Chain
# -------------------------
# Using ChatOpenAI here as an example; replace with Grok-compatible LLM if available
llm = ChatXAI(
    xai_api_key=grok_api_key ,
    model="grok-4-fast",
    temperature=0
)

sql_chain =  prompt | llm | StrOutputParser()

# -------------------------
# 5️⃣ Streamlit UI
# -------------------------
st.header("Ask your data a question")

table_name = st.text_input(
    "Enter table name (default):",
    value="PRD.ANALYTICS.MART_BANKS_SEMANTIC"
)

nlp_query = st.text_input("Enter your question (e.g., 'Show top 10 banks by revenue')")

if nlp_query and table_name:
    schema_text = get_table_schema(table_name)
    if schema_text:
        st.caption(f"📊 Table schema: {schema_text}")

        with st.spinner("🤖 Generating SQL with LangChain..."):
            sql_query = sql_chain.invoke({"nlp_query": nlp_query,
                                        "table_name": table_name,
                                        "schema": schema_text})

            sql_query = sql_query.strip().replace("```sql", "").replace("```", "")
            st.code(sql_query, language="sql")

            # Execute SQL
            try:
                df = session.sql(sql_query).to_pandas()
                if not df.empty:
                    st.success("✅ Query executed successfully!")
                    st.dataframe(df)
                else:
                    st.warning("⚠️ Query returned no results.")
            except Exception as e:
                st.error(f"❌ SQL execution error: {e}")
