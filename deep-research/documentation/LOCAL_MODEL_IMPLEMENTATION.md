# SmolLM3 Local Model Implementation Guide

## Prerequisites

### System Requirements
- **Python**: 3.11+
- **RAM**: Minimum 8GB, Recommended 16GB+
- **Storage**: 10GB free space for model and dependencies
- **GPU**: Optional (CUDA-compatible for acceleration)

### Dependencies Installation
```bash
# Install HuggingFace transformers and related packages
pip install transformers>=4.53.0
pip install torch>=2.0.0
pip install langchain-huggingface>=0.1.0
pip install accelerate>=0.20.0
pip install bitsandbytes>=0.41.0  # For quantization
```

## Implementation Steps

### Step 1: Update Dependencies

#### Update requirements.txt
```bash
# Add to requirements.txt
transformers>=4.53.0
torch>=2.0.0
langchain-huggingface>=0.1.0
accelerate>=0.20.0
bitsandbytes>=0.41.0
sentencepiece>=0.1.99  # For tokenization
```

#### Update pyproject.toml
```toml
[tool.poetry.dependencies]
# Add these new dependencies
transformers = "^4.53.0"
torch = "^2.0.0"
langchain-huggingface = "^0.1.0"
accelerate = "^0.20.0"
bitsandbytes = "^0.41.0"
sentencepiece = "^0.1.99"
```

### Step 2: Create Local Model Wrapper

#### Create Model Directory Structure
```bash
mkdir -p src/deep_research/models
touch src/deep_research/models/__init__.py
```

#### Implement SmolLM3 Wrapper
**File: `src/deep_research/models/local_llm.py`**

```python
"""
SmolLM3 Local Model Wrapper for LangChain Integration
"""

import logging
import os
from typing import Any, Dict, Iterator, List, Optional, Union, AsyncIterator

import torch
from transformers import (
    AutoModelForCausalLM, 
    AutoTokenizer, 
    BitsAndBytesConfig,
    TextStreamer
)
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult, LLMResult
from langchain_core.pydantic_v1 import Field
from langchain_core.runnables import run_in_executor
import asyncio

logger = logging.getLogger(__name__)


class SmolLM3ChatModel(BaseChatModel):
    """
    SmolLM3 Local Chat Model compatible with LangChain interface.
    
    This model wrapper enables SmolLM3 to work seamlessly with LangChain
    and LangGraph workflows while maintaining local deployment benefits.
    """
    
    model_path: str = Field(default="HuggingFaceTB/SmolLM3-3B")
    device: str = Field(default="auto")
    max_tokens: int = Field(default=8000)
    temperature: float = Field(default=0.1)
    top_p: float = Field(default=0.9)
    top_k: int = Field(default=50)
    use_quantization: bool = Field(default=True)
    quantization_config: Optional[Dict[str, Any]] = Field(default=None)
    
    # Internal attributes
    model: Optional[Any] = Field(default=None, exclude=True)
    tokenizer: Optional[Any] = Field(default=None, exclude=True)
    
    class Config:
        arbitrary_types_allowed = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize the SmolLM3 model and tokenizer."""
        try:
            logger.info(f"Loading SmolLM3 model from {self.model_path}")
            
            # Setup quantization if enabled
            if self.use_quantization:
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.bfloat16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    **(self.quantization_config or {})
                )
            else:
                quantization_config = None
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_path,
                trust_remote_code=True
            )
            
            # Ensure pad token is set
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Load model
            model_kwargs = {
                "trust_remote_code": True,
                "torch_dtype": torch.bfloat16,
            }
            
            if quantization_config:
                model_kwargs["quantization_config"] = quantization_config
            else:
                model_kwargs["device_map"] = self.device
            
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_path,
                **model_kwargs
            )
            
            # Move to device if not using quantization
            if not self.use_quantization and self.device != "auto":
                self.model = self.model.to(self.device)
            
            logger.info(f"Successfully loaded SmolLM3 model on {self.device}")
            
        except Exception as e:
            logger.error(f"Failed to initialize SmolLM3 model: {str(e)}")
            raise
    
    def _messages_to_prompt(self, messages: List[BaseMessage]) -> str:
        """Convert LangChain messages to SmolLM3 chat format."""
        formatted_messages = []
        
        for message in messages:
            if isinstance(message, SystemMessage):
                formatted_messages.append(f"<|im_start|>system\n{message.content}<|im_end|>")
            elif isinstance(message, HumanMessage):
                formatted_messages.append(f"<|im_start|>user\n{message.content}<|im_end|>")
            elif isinstance(message, AIMessage):
                formatted_messages.append(f"<|im_start|>assistant\n{message.content}<|im_end|>")
        
        # Add assistant prompt
        formatted_messages.append("<|im_start|>assistant\n")
        
        return "\n".join(formatted_messages)
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Generate response using SmolLM3."""
        try:
            # Convert messages to prompt
            prompt = self._messages_to_prompt(messages)
            
            # Tokenize input
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=self.max_tokens
            )
            
            # Move inputs to device
            if hasattr(self.model, 'device'):
                inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
            
            # Generation parameters
            generation_kwargs = {
                "max_new_tokens": kwargs.get("max_tokens", 2000),
                "temperature": kwargs.get("temperature", self.temperature),
                "top_p": kwargs.get("top_p", self.top_p),
                "top_k": kwargs.get("top_k", self.top_k),
                "do_sample": True,
                "pad_token_id": self.tokenizer.pad_token_id,
                "eos_token_id": self.tokenizer.eos_token_id,
            }
            
            # Add stop sequences
            if stop:
                stop_sequences = stop + ["<|im_end|>"]
                generation_kwargs["stop_strings"] = stop_sequences
            
            # Generate response
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    **generation_kwargs
                )
            
            # Decode response
            generated_text = self.tokenizer.decode(
                outputs[0][inputs["input_ids"].shape[1]:],
                skip_special_tokens=True
            )
            
            # Clean up response
            generated_text = self._clean_response(generated_text, stop)
            
            # Create chat generation
            message = AIMessage(content=generated_text)
            generation = ChatGeneration(message=message)
            
            return ChatResult(generations=[generation])
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}")
            raise
    
    def _clean_response(self, text: str, stop: Optional[List[str]] = None) -> str:
        """Clean and format the generated response."""
        # Remove stop sequences
        if stop:
            for stop_seq in stop:
                if stop_seq in text:
                    text = text.split(stop_seq)[0]
        
        # Remove common artifacts
        text = text.replace("<|im_end|>", "").strip()
        
        return text
    
    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Async generation wrapper."""
        return await run_in_executor(
            None,
            self._generate,
            messages,
            stop,
            run_manager,
            **kwargs
        )
    
    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGeneration]:
        """Stream generation support."""
        # For streaming, we'll implement a simple approach
        # In production, you might want more sophisticated streaming
        result = self._generate(messages, stop, run_manager, **kwargs)
        yield result.generations[0]
    
    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGeneration]:
        """Async streaming support."""
        result = await self._agenerate(messages, stop, run_manager, **kwargs)
        yield result.generations[0]
    
    @property
    def _llm_type(self) -> str:
        """Return LLM type for identification."""
        return "smollm3_local"
    
    @property
    def _identifying_params(self) -> Dict[str, Any]:
        """Return identifying parameters."""
        return {
            "model_path": self.model_path,
            "device": self.device,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "use_quantization": self.use_quantization,
        }


def create_smollm3_model(
    model_path: str = "HuggingFaceTB/SmolLM3-3B",
    device: str = "auto",
    use_quantization: bool = True,
    **kwargs
) -> SmolLM3ChatModel:
    """
    Factory function to create SmolLM3 model instance.
    
    Args:
        model_path: HuggingFace model path
        device: Device to run model on (auto, cpu, cuda)
        use_quantization: Whether to use 4-bit quantization
        **kwargs: Additional model parameters
    
    Returns:
        Configured SmolLM3ChatModel instance
    """
    return SmolLM3ChatModel(
        model_path=model_path,
        device=device,
        use_quantization=use_quantization,
        **kwargs
    )
```

### Step 3: Update Configuration System

#### Update Settings Class
**File: `src/deep_research/config/settings.py`**

```python
"""
Updated Settings configuration for Deep Research with Local Model support.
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
```

### Step 4: Create Model Factory

#### Model Factory Implementation
**File: `src/deep_research/models/model_factory.py`**

```python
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
```

### Step 5: Update Environment Configuration

#### Create Local Model Environment Template
**File: `.env.local`**

```bash
# Local Model Configuration
USE_LOCAL_MODEL=true
LOCAL_MODEL__MODEL_PATH=HuggingFaceTB/SmolLM3-3B
LOCAL_MODEL__DEVICE=auto
LOCAL_MODEL__MAX_TOKENS=8000
LOCAL_MODEL__TEMPERATURE=0.1
LOCAL_MODEL__USE_QUANTIZATION=true

# Tavily Configuration (still required for web search)
TAVILY_API_KEY=your-tavily-api-key

# Azure OpenAI Configuration (Fallback - Optional)
AZURE_OPENAI_API_KEY=your-azure-openai-key
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_API_VERSION=2025-01-01-preview

# Google Cloud Storage (Optional)
GCS_CREDENTIALS_JSON={"type": "service_account", ...}
GCS_BUCKET_NAME=your-bucket-name

# Debug Mode
DEBUG=false
```

### Step 6: Update Agent Integration

#### Update Research Agent
**File: `src/deep_research/agents/research_agent.py`** (Key Changes)

```python
# Add imports at the top
from deep_research.models.model_factory import create_research_model
from deep_research.config.settings import settings

# Replace the Azure OpenAI initialization section:
# OLD:
# llm = AzureChatOpenAI(
#     azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1"),
#     openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
#     azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", 
#                              "https://sales-ai-prod.openai.azure.com"),
#     api_key=os.getenv("AZURE_OPENAI_API_KEY"),
#     openai_api_type="azure"
# )

# NEW:
# Initialize LLM client based on configuration
llm = create_research_model()
logger.info(f"Initialized LLM: {llm._llm_type}")
```

#### Update URL Finder Agent
**File: `src/deep_research/agents/url_finder.py`** (Key Changes)

```python
# Add imports at the top
from deep_research.models.model_factory import create_url_finder_model
from deep_research.config.settings import settings

# Replace the Azure OpenAI initialization section:
# OLD:
# llm = AzureChatOpenAI(
#     openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
#     azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1"),
#     azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", "https://phx-sales-ai.openai.azure.com/"),
#     api_key=os.getenv("AZURE_OPENAI_API_KEY"),
# )

# NEW:
# Initialize URL finder LLM client
llm = create_url_finder_model()
logger.info(f"Initialized URL Finder LLM: {llm._llm_type}")
```

### Step 7: Testing and Validation

#### Create Test Script
**File: `scripts/test_local_model.py`**

```python
#!/usr/bin/env python3
"""
Test script for SmolLM3 local model integration.
"""

import asyncio
import sys
import time
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from deep_research.models.model_factory import (
    create_llm_client, 
    validate_model_setup,
    create_research_model
)
from deep_research.config.settings import settings
from langchain_core.messages import HumanMessage


async def test_model_initialization():
    """Test model initialization."""
    print("🔧 Testing model initialization...")
    
    try:
        # Test model validation
        is_valid = validate_model_setup()
        print(f"✅ Model validation: {'PASSED' if is_valid else 'FAILED'}")
        
        # Create model instance
        model = create_llm_client()
        print(f"✅ Model created: {model._llm_type}")
        print(f"📊 Model parameters: {model._identifying_params}")
        
        return model
    except Exception as e:
        print(f"❌ Model initialization failed: {str(e)}")
        return None


async def test_basic_generation(model):
    """Test basic text generation."""
    print("\n💬 Testing basic generation...")
    
    try:
        # Test simple generation
        messages = [HumanMessage(content="What is artificial intelligence?")]
        
        start_time = time.time()
        result = model.invoke(messages)
        end_time = time.time()
        
        print(f"✅ Generation successful")
        print(f"⏱️  Time taken: {end_time - start_time:.2f} seconds")
        print(f"📝 Response: {result.content[:200]}...")
        
        return True
    except Exception as e:
        print(f"❌ Generation failed: {str(e)}")
        return False


async def test_research_scenario(model):
    """Test research-specific scenario."""
    print("\n🔬 Testing research scenario...")
    
    try:
        # Create research-optimized model
        research_model = create_research_model()
        
        # Test research-style prompt
        messages = [HumanMessage(content="""
        Please provide a brief research summary about Microsoft Corporation including:
        1. Current business focus areas
        2. Recent major developments
        3. Market position
        
        Keep the response factual and structured.
        """)]
        
        start_time = time.time()
        result = research_model.invoke(messages)
        end_time = time.time()
        
        print(f"✅ Research generation successful")
        print(f"⏱️  Time taken: {end_time - start_time:.2f} seconds")
        print(f"📝 Research summary length: {len(result.content)} characters")
        
        return True
    except Exception as e:
        print(f"❌ Research generation failed: {str(e)}")
        return False


async def test_performance_metrics():
    """Test performance metrics."""
    print("\n📊 Testing performance metrics...")
    
    try:
        model = create_llm_client()
        test_prompts = [
            "What is machine learning?",
            "Explain quantum computing in simple terms.",
            "What are the benefits of renewable energy?"
        ]
        
        total_time = 0
        successful_generations = 0
        
        for i, prompt in enumerate(test_prompts, 1):
            try:
                print(f"  Test {i}/3: {prompt[:30]}...")
                
                start_time = time.time()
                result = model.invoke([HumanMessage(content=prompt)])
                end_time = time.time()
                
                generation_time = end_time - start_time
                total_time += generation_time
                successful_generations += 1
                
                print(f"    ✅ Completed in {generation_time:.2f}s")
                
            except Exception as e:
                print(f"    ❌ Failed: {str(e)}")
        
        if successful_generations > 0:
            avg_time = total_time / successful_generations
            print(f"\n📈 Performance Summary:")
            print(f"  • Successful generations: {successful_generations}/{len(test_prompts)}")
            print(f"  • Average generation time: {avg_time:.2f}s")
            print(f"  • Total test time: {total_time:.2f}s")
        
        return successful_generations == len(test_prompts)
        
    except Exception as e:
        print(f"❌ Performance testing failed: {str(e)}")
        return False


async def main():
    """Main test runner."""
    print("🚀 SmolLM3 Local Model Integration Test")
    print("=" * 50)
    
    # Print configuration
    print(f"📋 Configuration:")
    print(f"  • Use Local Model: {settings.USE_LOCAL_MODEL}")
    print(f"  • Model Path: {settings.LOCAL_MODEL.MODEL_PATH}")
    print(f"  • Device: {settings.LOCAL_MODEL.DEVICE}")
    print(f"  • Quantization: {settings.LOCAL_MODEL.USE_QUANTIZATION}")
    
    # Run tests
    test_results = []
    
    # Test 1: Model initialization
    model = await test_model_initialization()
    test_results.append(model is not None)
    
    if model:
        # Test 2: Basic generation
        test_results.append(await test_basic_generation(model))
        
        # Test 3: Research scenario
        test_results.append(await test_research_scenario(model))
        
        # Test 4: Performance metrics
        test_results.append(await test_performance_metrics())
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary:")
    passed_tests = sum(test_results)
    total_tests = len(test_results)
    
    print(f"  • Passed: {passed_tests}/{total_tests}")
    print(f"  • Success Rate: {(passed_tests/total_tests)*100:.1f}%")
    
    if passed_tests == total_tests:
        print("🎉 All tests passed! SmolLM3 integration is ready.")
        return 0
    else:
        print("⚠️  Some tests failed. Please check the logs above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
```

### Step 8: Installation and Setup Script

#### Create Setup Script
**File: `scripts/setup_local_model.py`**

```python
#!/usr/bin/env python3
"""
Setup script for SmolLM3 local model integration.
"""

import os
import subprocess
import sys
from pathlib import Path


def run_command(command, description):
    """Run a command and handle errors."""
    print(f"🔧 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e.stderr}")
        return False


def check_python_version():
    """Check Python version compatibility."""
    print("🐍 Checking Python version...")
    python_version = sys.version_info
    
    if python_version >= (3, 11):
        print(f"✅ Python {python_version.major}.{python_version.minor} is compatible")
        return True
    else:
        print(f"❌ Python {python_version.major}.{python_version.minor} is not compatible. Requires Python 3.11+")
        return False


def install_dependencies():
    """Install required dependencies."""
    dependencies = [
        "transformers>=4.53.0",
        "torch>=2.0.0", 
        "langchain-huggingface>=0.1.0",
        "accelerate>=0.20.0",
        "bitsandbytes>=0.41.0",
        "sentencepiece>=0.1.99"
    ]
    
    print("📦 Installing dependencies...")
    for dep in dependencies:
        if not run_command(f"pip install {dep}", f"Installing {dep}"):
            return False
    return True


def download_model():
    """Download SmolLM3 model."""
    print("📥 Downloading SmolLM3 model...")
    
    download_script = """
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

print("Downloading SmolLM3-3B model...")
model_path = "HuggingFaceTB/SmolLM3-3B"

# Download tokenizer
tokenizer = AutoTokenizer.from_pretrained(model_path)
print("✅ Tokenizer downloaded")

# Download model 
model = AutoModelForCausalLM.from_pretrained(
    model_path,
    torch_dtype=torch.bfloat16,
    trust_remote_code=True
)
print("✅ Model downloaded")

print("🎉 SmolLM3 model download completed!")
"""
    
    try:
        with open("temp_download.py", "w") as f:
            f.write(download_script)
        
        result = subprocess.run([sys.executable, "temp_download.py"], 
                              check=True, capture_output=True, text=True)
        print("✅ Model download completed")
        
        # Clean up
        os.remove("temp_download.py")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Model download failed: {e.stderr}")
        if os.path.exists("temp_download.py"):
            os.remove("temp_download.py")
        return False


def create_env_file():
    """Create environment file for local model."""
    env_content = """
# Local Model Configuration
USE_LOCAL_MODEL=true
LOCAL_MODEL__MODEL_PATH=HuggingFaceTB/SmolLM3-3B
LOCAL_MODEL__DEVICE=auto
LOCAL_MODEL__MAX_TOKENS=8000
LOCAL_MODEL__TEMPERATURE=0.1
LOCAL_MODEL__USE_QUANTIZATION=true

# Tavily Configuration (Required for web search)
TAVILY_API_KEY=your-tavily-api-key-here

# Azure OpenAI Configuration (Optional fallback)
# AZURE_OPENAI_API_KEY=your-azure-openai-key
# AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
# AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
# AZURE_OPENAI_API_VERSION=2025-01-01-preview

# Google Cloud Storage (Optional)
# GCS_CREDENTIALS_JSON={"type": "service_account", ...}
# GCS_BUCKET_NAME=your-bucket-name

# Debug Mode
DEBUG=false
""".strip()
    
    env_file = Path(".env.local")
    if not env_file.exists():
        print("📝 Creating local environment file...")
        with open(env_file, "w") as f:
            f.write(env_content)
        print(f"✅ Created {env_file}")
        print("⚠️  Please update the TAVILY_API_KEY in .env.local")
    else:
        print("ℹ️  Environment file already exists")
    
    return True


def main():
    """Main setup function."""
    print("🚀 SmolLM3 Local Model Setup")
    print("=" * 40)
    
    setup_steps = [
        ("Check Python version", check_python_version),
        ("Install dependencies", install_dependencies),
        ("Download SmolLM3 model", download_model),
        ("Create environment file", create_env_file),
    ]
    
    failed_steps = []
    
    for step_name, step_func in setup_steps:
        if not step_func():
            failed_steps.append(step_name)
    
    print("\n" + "=" * 40)
    print("📊 Setup Summary:")
    
    if not failed_steps:
        print("🎉 Setup completed successfully!")
        print("\nNext steps:")
        print("1. Update TAVILY_API_KEY in .env.local")
        print("2. Run: python scripts/test_local_model.py")
        print("3. Start using the local model in your workflow")
        return 0
    else:
        print(f"❌ Setup failed. Failed steps: {', '.join(failed_steps)}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
```

## Usage Instructions

### Quick Setup
```bash
# 1. Run setup script
python scripts/setup_local_model.py

# 2. Update environment variables
cp .env.local .env
# Edit .env with your Tavily API key

# 3. Test installation
python scripts/test_local_model.py

# 4. Run workflow with local model
python run_research.py
```

### Configuration Options

#### GPU Acceleration
```bash
# For CUDA support
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# Update device in .env
LOCAL_MODEL__DEVICE=cuda
```

#### Memory Optimization
```bash
# Enable quantization for lower memory usage
LOCAL_MODEL__USE_QUANTIZATION=true

# Adjust max tokens based on available memory
LOCAL_MODEL__MAX_TOKENS=4000  # Reduce for lower memory systems
```

### Troubleshooting

#### Common Issues

1. **Out of Memory Error**
   ```bash
   # Reduce max tokens or enable quantization
   LOCAL_MODEL__MAX_TOKENS=2000
   LOCAL_MODEL__USE_QUANTIZATION=true
   ```

2. **Model Download Fails**
   ```bash
   # Clear cache and retry
   rm -rf ~/.cache/huggingface/
   python scripts/setup_local_model.py
   ```

3. **Performance Issues**
   ```bash
   # Use GPU acceleration
   LOCAL_MODEL__DEVICE=cuda
   
   # Or reduce model load
   LOCAL_MODEL__USE_QUANTIZATION=true
   ```

This implementation provides a complete, production-ready integration of SmolLM3 with your existing Deep Research workflow while maintaining compatibility and providing fallback options. 