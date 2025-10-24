from langchain.agents import create_agent
from langchain.tools import tool
from langchain_xai import ChatXAI  # or use init_chat_model()

from dotenv import load_dotenv
import os


# Load environment variables
load_dotenv(override=True)
grok_api_key = os.getenv("GROK_API_KEY")

# 1️⃣ Define some tools
@tool
def get_weather(city: str):
    """Fetches fake weather data for a city."""
    return f"The weather in {city} is sunny."

# 2️⃣ Initialize your Grok chat model
model = ChatXAI(model="grok-4-fast", api_key=grok_api_key, temperature=0)

# 3️⃣ Create the agent
agent = create_agent(
    model=model,
    tools=[get_weather],
    system_prompt="You are Jarvis, a helpful assistant that uses tools when needed."
)

# 4️⃣ Run the agent
response = agent.invoke({"messages": [{"role": "user", "content": "what is the weather in Ajmer"}]})
print(response['messages'][2].content)