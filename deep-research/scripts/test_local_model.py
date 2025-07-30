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