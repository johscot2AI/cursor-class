# SmolLM3 Local Model Integration Design

## Overview

This document outlines the design for refactoring the Deep Research workflow to use SmolLM3 (3B parameter model) from HuggingFace instead of the current Azure OpenAI configuration. The integration maintains the existing workflow architecture while providing cost efficiency, data privacy, and local deployment benefits.

## Current System Analysis

### Current Azure OpenAI Integration Points
1. **Research Agent** (`src/deep_research/agents/research_agent.py`)
   - Uses `AzureChatOpenAI` for LLM interactions
   - Configured with gpt-4.1 deployment
   - Integration with open_deep_research library

2. **URL Finder** (`src/deep_research/agents/url_finder.py`)
   - Uses Azure OpenAI for URL discovery
   - LangGraph workflow integration

3. **Configuration System** (`src/deep_research/config/settings.py`)
   - Azure-specific environment variables
   - API key management

### Current Dependencies
- `langchain-openai>=0.3.0`
- `langgraph>=0.2.0`
- `open-deep-research` (git repository)

## Target Architecture: SmolLM3 Integration

### 1. Model Selection Rationale

**SmolLM3-3B-Instruct** Features:
- **Size**: 3B parameters (optimal for local deployment)
- **Context**: 128k tokens (sufficient for research tasks)
- **Capabilities**: Multilingual, reasoning, tool calling
- **Performance**: Competitive with 4B models
- **Deployment**: Easy integration with transformers library

### 2. Technical Architecture

#### Local Model Layer
```python
# New: src/deep_research/models/local_llm.py
class SmolLM3LocalLLM:
    """Local SmolLM3 model wrapper compatible with LangChain"""
    
    def __init__(self, model_path: str, device: str = "auto"):
        self.model = AutoModelForCausalLM.from_pretrained(model_path)
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.device = device
    
    def invoke(self, messages, **kwargs):
        # LangChain-compatible interface
        pass
    
    def stream(self, messages, **kwargs):
        # Streaming support for real-time output
        pass
```

#### Configuration Updates
```python
# Updated: src/deep_research/config/settings.py
class Settings(BaseSettings):
    # Local Model Configuration
    LOCAL_MODEL_PATH: str = "HuggingFaceTB/SmolLM3-3B"
    LOCAL_MODEL_DEVICE: str = "auto"  # auto, cpu, cuda
    LOCAL_MODEL_MAX_TOKENS: int = 8000
    LOCAL_MODEL_TEMPERATURE: float = 0.1
    
    # Legacy Azure Config (for gradual migration)
    USE_LOCAL_MODEL: bool = True
    AZURE_OPENAI_API_KEY: str = ""  # Optional fallback
```

#### Agent Integration Strategy
```python
# Updated: src/deep_research/agents/research_agent.py
def get_llm_client(use_local: bool = True):
    """Factory function for LLM client selection"""
    if use_local:
        return SmolLM3LocalLLM(
            model_path=settings.LOCAL_MODEL_PATH,
            device=settings.LOCAL_MODEL_DEVICE
        )
    else:
        # Fallback to Azure OpenAI
        return AzureChatOpenAI(...)
```

### 3. Workflow Integration Points

#### Research Agent Modifications
- Replace `AzureChatOpenAI` with `SmolLM3LocalLLM`
- Maintain LangChain interface compatibility
- Preserve existing research workflow logic
- Support both local and cloud fallback modes

#### URL Finder Updates
- Integrate local model for URL discovery
- Maintain existing search functionality
- Preserve Tavily API integration for web search

#### LangGraph Integration
- Compatible with existing LangGraph workflows
- Maintains state management and checkpointing
- Preserves streaming capabilities

### 4. Performance Considerations

#### Resource Requirements
- **Minimum RAM**: 8GB (for model + inference)
- **Recommended RAM**: 16GB (for optimal performance)
- **GPU**: Optional but recommended (CUDA/Metal support)
- **Storage**: ~6GB for model files

#### Optimization Strategies
- **Model Quantization**: 4-bit/8-bit quantization for memory efficiency
- **Batching**: Batch processing for multiple research tasks
- **Caching**: Model loading and tokenization caching
- **Streaming**: Token-level streaming for real-time output

### 5. Migration Strategy

#### Phase 1: Infrastructure Setup
1. Add HuggingFace transformers dependencies
2. Create local model wrapper classes
3. Update configuration system
4. Add feature flags for gradual rollout

#### Phase 2: Agent Integration
1. Integrate local model in research agent
2. Update URL finder with local model
3. Test compatibility with existing workflows
4. Performance optimization and tuning

#### Phase 3: Production Deployment
1. Full migration to local model
2. Remove Azure dependencies (optional)
3. Documentation and training updates
4. Monitoring and performance validation

### 6. Compatibility Matrix

| Component | Local Model Support | Azure Fallback | Status |
|-----------|-------------------|---------------|--------|
| Research Agent | ✅ | ✅ | To Implement |
| URL Finder | ✅ | ✅ | To Implement |
| LangGraph Workflows | ✅ | ✅ | Compatible |
| Tavily Search | ✅ | ✅ | No Changes |
| Report Generation | ✅ | ✅ | No Changes |
| Cloud Storage | ✅ | ✅ | No Changes |

### 7. Benefits Analysis

#### Cost Benefits
- **Zero API Costs**: No per-token charges
- **Predictable Costs**: Fixed infrastructure costs
- **Scalability**: Linear scaling with hardware

#### Privacy & Security
- **Data Locality**: All processing on local infrastructure
- **No External API Calls**: Reduced data exposure
- **Compliance**: Better regulatory compliance

#### Performance Benefits
- **No Network Latency**: Faster response times
- **Offline Capability**: Works without internet connectivity
- **Customization**: Model fine-tuning possibilities

### 8. Risk Mitigation

#### Technical Risks
- **Model Quality**: Extensive testing vs Azure GPT-4
- **Resource Constraints**: Hardware requirement validation
- **Integration Complexity**: Thorough compatibility testing

#### Mitigation Strategies
- **Hybrid Deployment**: Azure fallback for critical tasks
- **Performance Monitoring**: Comprehensive metrics collection
- **Gradual Migration**: Phased rollout approach

### 9. Success Metrics

#### Performance Metrics
- **Response Quality**: Comparison with existing outputs
- **Processing Speed**: Time per research task
- **Resource Utilization**: Memory and CPU usage
- **Cost Savings**: Monthly operational cost reduction

#### Quality Metrics
- **Research Accuracy**: Factual accuracy validation
- **Report Completeness**: Content depth analysis
- **User Satisfaction**: Stakeholder feedback

## Next Steps

1. **Infrastructure Setup**: Install and configure SmolLM3
2. **Model Wrapper Development**: Create LangChain-compatible interface
3. **Agent Integration**: Update research and URL finder agents
4. **Testing & Validation**: Comprehensive testing of workflows
5. **Performance Optimization**: Tuning and optimization
6. **Documentation**: Implementation and usage guides

This design ensures a smooth transition to local model deployment while maintaining the robustness and functionality of the existing Deep Research workflow. 