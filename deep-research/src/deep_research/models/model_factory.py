"""
Model Factory for creating LLM instances based on configuration.
"""

import logging
from typing import Union, Optional

from deep_research.config.settings import settings
from deep_research.models.local_llm import SmolLM3ChatModel, create_smollm3_model

logger = logging.getLogger(__name__)

# Type alias for supported models
SupportedModel = Union[SmolLM3ChatModel, object]  # object for Azure models


def create_llm_client(
    use_local: Optional[bool] = None,
    model_path: Optional[str] = None,
    device: Optional[str] = None,
    **kwargs
) -> SupportedModel:
    """
    Factory function to create LLM client based on configuration.
    
    Args:
        use_local: Override global setting for local model usage
        model_path: Override default model path
        device: Override default device
        **kwargs: Additional model parameters
    
    Returns:
        Configured LLM client instance
    """
    # Determine whether to use local model
    use_local_model = use_local if use_local is not None else settings.USE_LOCAL_MODEL
    
    if use_local_model:
        logger.info("Creating local SmolLM3 model instance")
        return _create_local_model(model_path, device, **kwargs)
    else:
        logger.info("Creating Azure OpenAI model instance")
        return _create_azure_model(**kwargs)


def _create_local_model(
    model_path: Optional[str] = None,
    device: Optional[str] = None,
    **kwargs
) -> SmolLM3ChatModel:
    """Create local SmolLM3 model instance."""
    try:
        # Use provided parameters or fall back to settings
        model_config = {
            "model_path": model_path or settings.LOCAL_MODEL.MODEL_PATH,
            "device": device or settings.LOCAL_MODEL.DEVICE,
            "max_tokens": settings.LOCAL_MODEL.MAX_TOKENS,
            "temperature": settings.LOCAL_MODEL.TEMPERATURE,
            "top_p": settings.LOCAL_MODEL.TOP_P,
            "top_k": settings.LOCAL_MODEL.TOP_K,
            "use_quantization": settings.LOCAL_MODEL.USE_QUANTIZATION,
            **kwargs
        }
        
        logger.info(f"Initializing SmolLM3 with config: {model_config}")
        return create_smollm3_model(**model_config)
        
    except Exception as e:
        logger.error(f"Failed to create local model: {str(e)}")
        if settings.AZURE_OPENAI_API_KEY:
            logger.info("Falling back to Azure OpenAI")
            return _create_azure_model(**kwargs)
        else:
            raise


def _create_azure_model(**kwargs):
    """Create Azure OpenAI model instance (fallback)."""
    try:
        from langchain_openai import AzureChatOpenAI
        
        azure_config = {
            "azure_deployment": settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            "openai_api_version": settings.AZURE_OPENAI_API_VERSION,
            "azure_endpoint": settings.AZURE_OPENAI_ENDPOINT,
            "api_key": settings.AZURE_OPENAI_API_KEY,
            "openai_api_type": "azure",
            **kwargs
        }
        
        logger.info("Initializing Azure OpenAI model")
        return AzureChatOpenAI(**azure_config)
        
    except Exception as e:
        logger.error(f"Failed to create Azure model: {str(e)}")
        raise


def validate_model_setup() -> bool:
    """
    Validate that the model setup is correct.
    
    Returns:
        True if model can be created successfully
    """
    try:
        # Test model creation
        model = create_llm_client()
        logger.info("Model validation successful")
        return True
    except Exception as e:
        logger.error(f"Model validation failed: {str(e)}")
        return False


# Convenience functions for specific model types
def create_research_model(**kwargs) -> SupportedModel:
    """Create model instance specifically for research tasks."""
    return create_llm_client(
        temperature=0.1,  # Lower temperature for factual research
        max_tokens=8000,  # Longer context for detailed research
        **kwargs
    )


def create_url_finder_model(**kwargs) -> SupportedModel:
    """Create model instance specifically for URL finding tasks."""
    return create_llm_client(
        temperature=0.0,  # Very low temperature for factual URL finding
        max_tokens=1000,  # Shorter context for URL discovery
        **kwargs
    ) 