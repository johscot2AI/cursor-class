"""
Settings configuration for Deep Research with Local Model support.
"""

import os
from typing import List, Optional
from pydantic import BaseModel, model_validator
from pydantic_settings import BaseSettings


class LocalModelSettings(BaseModel):
    """Local model configuration settings."""
    MODEL_PATH: str = "HuggingFaceTB/SmolLM3-3B"
    DEVICE: str = "auto"  # auto, cpu, cuda
    MAX_TOKENS: int = 8000
    TEMPERATURE: float = 0.1
    TOP_P: float = 0.9
    TOP_K: int = 50
    USE_QUANTIZATION: bool = True
    BATCH_SIZE: int = 1


class Settings(BaseSettings):
    """Configuration settings for Deep Research workflow."""
    
    # Model Selection
    USE_LOCAL_MODEL: bool = True
    
    # Local Model Configuration
    LOCAL_MODEL: LocalModelSettings = LocalModelSettings()
    
    # Azure OpenAI Configuration (Fallback)
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = "https://sales-ai-prod.openai.azure.com"
    AZURE_OPENAI_DEPLOYMENT_NAME: str = "gpt-4.1"
    AZURE_OPENAI_API_VERSION: str = "2025-01-01-preview"
    
    # Tavily Configuration
    TAVILY_API_KEY: str = ""
    
    # Google Cloud Storage Configuration
    GCS_BUCKET_NAME: str = "sales-ai-dev-outcomes-6f1ce1c"
    GCS_CREDENTIALS_PATH: str = ""
    GCS_CREDENTIALS_JSON: str = ""
    
    # CSV Processing Configuration
    CSV_INPUT_PATH: List[str] = []
    CSV_OUTPUT_DIR: str = "outputs"
    
    # Research Configuration
    RESEARCH_OUTPUT_DIR: str = "research_outputs"
    MIN_BOOKING_THRESHOLD: float = 300.0  # 300K minimum booking
    DAYS_TO_SKIP: int = 30  # Skip if processed within last 30 days
    
    # Processing Limits
    MAX_CONCURRENT_REQUESTS: int = 5
    REQUEST_DELAY_SECONDS: float = 1.0
    
    # Environment Configuration
    DEBUG: bool = False
    BASE_DIR: str = "."
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "extra": "ignore",
        "env_nested_delimiter": "__"
    }
    
    @model_validator(mode='after')
    def validate_required_settings(self):
        """Validate that required settings are provided."""
        # Check API keys
        if not self.TAVILY_API_KEY:
            self.TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
        
        # Only validate Azure OpenAI if not using local model
        if not self.USE_LOCAL_MODEL:
            if not self.AZURE_OPENAI_API_KEY:
                self.AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
        
        # Set up Google Cloud credentials
        if not self.GCS_CREDENTIALS_JSON and not self.GCS_CREDENTIALS_PATH:
            self.GCS_CREDENTIALS_JSON = os.getenv("GCS_CREDENTIALS_JSON", "")
            self.GCS_CREDENTIALS_PATH = os.getenv("GCS_CREDENTIALS_PATH", "")
        
        return self


# Global settings instance
settings = Settings() 