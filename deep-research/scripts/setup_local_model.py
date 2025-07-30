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