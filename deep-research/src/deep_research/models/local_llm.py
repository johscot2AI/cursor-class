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
try:
    from pydantic import Field
except ImportError:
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
                # Get the quantization config value, ensuring it's a dict or None
                quant_config_dict = self.quantization_config
                if quant_config_dict is None:
                    quant_config_dict = {}
                
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.bfloat16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    **quant_config_dict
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