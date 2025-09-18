"""DeepAgents - Intelligent Research Assistant.

A LangGraph-based research agent that combines OpenAI and Tavily for comprehensive research.
"""

from __future__ import annotations

import os
from typing import Annotated, Any, Dict, List, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode


class Context(TypedDict):
    """Context parameters for the research agent."""
    
    research_depth: int  # Number of search results to analyze
    max_sources: int     # Maximum sources to include


class ResearchState(TypedDict):
    """State for the research agent workflow."""
    
    messages: Annotated[List[BaseMessage], add_messages]
    research_query: str
    search_results: List[Dict]
    current_step: str


# Initialize tools (only if API keys are available)
tools = []
tavily_tool = None
llm = None
llm_with_tools = None

# Initialize Tavily if API key is available
if os.getenv("TAVILY_API_KEY"):
    tavily_tool = TavilySearch(
        max_results=5,
        search_depth="advanced"
    )
    tools.append(tavily_tool)

# Initialize LLM if API key is available
if os.getenv("OPENAI_API_KEY"):
    llm = ChatOpenAI(
        model="gpt-4o-mini",  # Using mini for cost efficiency
        temperature=0.1,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    llm_with_tools = llm.bind_tools(tools) if tools else llm
else:
    # Fallback for testing without API key
    from langchain_core.language_models.fake import FakeListLLM
    llm = FakeListLLM(responses=["I'm a test response from DeepAgents!"])
    llm_with_tools = llm


async def research_agent(state: ResearchState) -> Dict[str, Any]:
    """Main research agent that processes user queries and coordinates research."""
    messages = state.get("messages", [])
    
    if not messages:
        return {"messages": [AIMessage(content="Hello! I'm DeepAgents, your research assistant. What would you like me to research for you?")]}
    
    # Process with LLM that has tools bound
    response = llm_with_tools.invoke(messages)
    
    # Update research query from the latest human message
    research_query = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            research_query = msg.content
            break
    
    return {
        "messages": [response],
        "research_query": research_query,
        "current_step": "research_processing"
    }


def should_continue(state: ResearchState) -> str:
    """Determine the next step in the research workflow."""
    messages = state.get("messages", [])
    
    if not messages:
        return END
        
    last_message = messages[-1]
    
    # Check if the last message has tool calls (this triggers tool execution)
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    
    # Otherwise end the conversation
    return END


# Create tool node (only if tools are available)
tool_node = ToolNode(tools) if tools else None


# Define the graph
workflow = StateGraph(ResearchState)

# Add nodes
workflow.add_node("research_agent", research_agent)
if tool_node:
    workflow.add_node("tools", tool_node)

# Add edges
workflow.add_edge("__start__", "research_agent")

if tool_node:
    workflow.add_conditional_edges(
        "research_agent",
        should_continue,
        {
            "tools": "tools",
            END: END
        }
    )
    workflow.add_edge("tools", "research_agent")
else:
    # If no tools, just end after research_agent
    workflow.add_edge("research_agent", END)

# Compile the graph
graph = workflow.compile(name="DeepAgents Research Assistant")
