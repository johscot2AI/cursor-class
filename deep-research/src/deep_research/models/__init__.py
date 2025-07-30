"""
Models module for Deep Research.

This module provides local model implementations and factories for
creating LLM instances compatible with LangChain and LangGraph workflows.
"""

from .local_llm import SmolLM3ChatModel, create_smollm3_model
from .model_factory import (
    create_llm_client,
    create_research_model,
    create_url_finder_model,
    validate_model_setup,
    SupportedModel
)

__all__ = [
    "SmolLM3ChatModel",
    "create_smollm3_model",
    "create_llm_client",
    "create_research_model", 
    "create_url_finder_model",
    "validate_model_setup",
    "SupportedModel"
] 