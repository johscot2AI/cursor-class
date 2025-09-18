# DeepAgents - Intelligent Research Assistant

[![CI](https://github.com/langchain-ai/new-langgraph-project/actions/workflows/unit-tests.yml/badge.svg)](https://github.com/langchain-ai/new-langgraph-project/actions/workflows/unit-tests.yml)
[![Integration Tests](https://github.com/langchain-ai/new-langgraph-project/actions/workflows/integration-tests.yml/badge.svg)](https://github.com/langchain-ai/new-langgraph-project/actions/workflows/integration-tests.yml)

DeepAgents is an intelligent research and analysis agent system built on [LangGraph](https://github.com/langchain-ai/langgraph) that combines OpenAI's language models with Tavily's web search capabilities to provide comprehensive, real-time research and insights.

<div align="center">
  <img src="./static/studio_ui.png" alt="Graph view in LangGraph studio UI" width="75%" />
</div>

## Features

🔍 **Intelligent Research**: Autonomous multi-step research on complex topics  
🌐 **Real-time Web Search**: Powered by Tavily for current information  
🧠 **AI Analysis**: OpenAI-powered synthesis and insight generation  
💬 **Conversational Interface**: Multi-turn conversations with memory  
⚡ **Streaming Responses**: Real-time progress updates  
🛠 **Local Development**: Easy setup with `langgraph dev`

## Architecture

DeepAgents uses a multi-agent architecture with specialized nodes:
- **Research Coordinator**: Orchestrates the research process
- **Search Agent**: Executes intelligent web searches
- **Analysis Agent**: Synthesizes information and generates insights
- **Tool Integration**: Seamless Tavily and OpenAI API integration

## Quick Start

### Prerequisites

- Python 3.11+
- [OpenAI API key](https://platform.openai.com/api-keys)
- [Tavily API key](https://app.tavily.com/home) (free tier available)
- [LangSmith API key](https://smith.langchain.com/settings) (optional, for tracing)

### Installation

1. **Install dependencies and LangGraph CLI**:
```bash
cd /path/to/deepagents
pip install -e . "langgraph-cli[inmem]"
```

2. **Configure environment variables**:
```bash
cp .env.example .env
```

Edit `.env` with your API keys:
```text
# Required
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...

# Optional (for tracing and monitoring)
LANGSMITH_API_KEY=lsv2...
LANGSMITH_TRACING=true
```

3. **Start the LangGraph development server**:
```bash
langgraph dev
```

4. **Access the application**:
   - **API**: http://localhost:2024
   - **LangGraph Studio**: https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024
   - **API Docs**: http://localhost:2024/docs

### Safari Users
Use the tunnel flag for Safari compatibility:
```bash
langgraph dev --tunnel
```

## Usage Examples

### Basic Research Query
```python
from langgraph_sdk import get_client

client = get_client(url="http://localhost:2024")

# Stream research results
async for chunk in client.runs.stream(
    None,  # Threadless run
    "agent",
    input={"messages": [{"role": "human", "content": "Research the latest developments in AI agents"}]},
):
    print(f"Event: {chunk.event}")
    print(chunk.data)
```

### Multi-turn Conversation
```python
# Create a thread for persistent conversation
thread = await client.threads.create()

# First query
await client.runs.create(
    thread["thread_id"],
    "agent", 
    input={"messages": [{"role": "human", "content": "What are the main AI trends in 2024?"}]}
)

# Follow-up query (maintains context)
await client.runs.create(
    thread["thread_id"],
    "agent",
    input={"messages": [{"role": "human", "content": "Tell me more about the first trend you mentioned"}]}
)
```

## Customization

### 1. Modify Research Behavior
Edit `src/agent/graph.py` to customize:
- **Research depth**: Adjust how many sources to search
- **Analysis style**: Change how information is synthesized  
- **Output format**: Modify response structure

### 2. Add Custom Tools
Extend the agent with additional tools:
```python
from langchain_community.tools import WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper

wikipedia = WikipediaQueryRun(api_wrapper=WikipediaAPIWrapper())
tools.append(wikipedia)
```

### 3. Configure Search Parameters
Customize Tavily search behavior:
```python
tavily_tool = TavilySearch(
    max_results=10,           # More comprehensive results
    search_depth="advanced",  # Deeper search
    include_domains=["edu", "gov"],  # Academic sources only
)
```

## Development

### Local Development with LangGraph Studio
- **Visual Debugging**: Use LangGraph Studio to visualize and debug your agent workflows
- **Hot Reload**: Local changes are automatically applied without restarting
- **State Management**: Edit past states and rerun from specific points
- **Thread Management**: Create new threads using the `+` button

### Testing
```bash
# Run unit tests
pytest tests/unit_tests/

# Run integration tests  
pytest tests/integration_tests/

# Run all tests
pytest tests/
```

### Monitoring and Observability
- **LangSmith Integration**: Automatic tracing when `LANGSMITH_TRACING=true`
- **Performance Metrics**: Monitor API response times and success rates
- **Cost Tracking**: Track OpenAI and Tavily API usage

## Project Structure

```
deepagents/
├── src/agent/
│   ├── graph.py          # Main agent graph definition
│   ├── nodes.py          # Individual agent nodes
│   ├── tools.py          # Tool configurations
│   └── state.py          # State management
├── tests/
│   ├── unit_tests/       # Unit tests
│   └── integration_tests/# Integration tests
├── product_requirements.md
├── technical_implementation.md
├── .env                  # Environment variables
├── langgraph.json       # LangGraph configuration
└── pyproject.toml       # Python dependencies
```

## Documentation

- 📋 **[Product Requirements](./product_requirements.md)**: Detailed feature specifications and user stories
- 🔧 **[Technical Implementation](./technical_implementation.md)**: Architecture details and best practices  
- 📖 **[LangGraph Documentation](https://langchain-ai.github.io/langgraph/)**: Official LangGraph guides and references

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes and add tests
4. Run tests (`pytest tests/`)
5. Commit changes (`git commit -m 'Add amazing feature'`)
6. Push to branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

