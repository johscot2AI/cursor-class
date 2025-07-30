"""
Environment configuration loader for Deep Research.

This module loads environment variables from the .env file in the project root.
"""

import os
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

# Import logging configuration
try:
    from .logging_config import get_logger
except ImportError:
    # Fallback for when module is run directly
    try:
        from logging_config import get_logger
    except ImportError:
        # Final fallback - create a simple logger
        import logging

        def get_logger(name):
            logger = logging.getLogger(name)
            if not logger.handlers:
                handler = logging.StreamHandler()
                formatter = logging.Formatter(
                    "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                )
                handler.setFormatter(formatter)
                logger.addHandler(handler)
                logger.setLevel(logging.INFO)
            return logger


# Set up logger for this module
logger = get_logger(__name__)


# Load environment variables from .env file
def load_env_config():
    """Load environment variables from .env file."""
    # Find .env file in project root (go up directories to find it)
    current_dir = Path(__file__).parent

    # Try different locations for .env file
    env_paths = [
        current_dir.parent.parent.parent / ".env",  # deep_research root
        current_dir.parent.parent.parent.parent / ".env",  # code directory
        current_dir.parent.parent.parent.parent.parent / ".env",  # warehouse root
        Path.cwd() / ".env",  # current working directory
        Path(
            "/Users/johscot2/Library/CloudStorage/OneDrive-Cisco/Warehouse/code/.env"
        ),  # absolute path
    ]

    # Try to load .env file
    if load_dotenv:
        for env_path in env_paths:
            if env_path.exists():
                logger.info(f"Loading .env file from: {env_path}")
                load_dotenv(env_path)
                return True

    logger.warning("No .env file found or python-dotenv not available")
    return False


# Load environment variables when this module is imported
_env_loaded = load_env_config()


def get_env_var(key: str, default: Optional[str] = None) -> Optional[str]:
    """Get environment variable with fallback."""
    value = os.getenv(key, default)
    if value is None:
        logger.debug(f"Environment variable {key} not found")
    return value


def get_openai_api_key() -> Optional[str]:
    """Get OpenAI API key from environment."""
    # Try both standard and Azure OpenAI keys
    standard_key = get_env_var("OPENAI_API_KEY")
    azure_key = get_env_var("AZURE_OPENAI_API_KEY")

    if azure_key:
        logger.debug("Using Azure OpenAI API key")
        return azure_key
    elif standard_key:
        logger.debug("Using standard OpenAI API key")
        return standard_key
    else:
        logger.warning("No OpenAI API key found in environment")
        return None


def get_azure_openai_config() -> dict:
    """Get Azure OpenAI configuration from environment."""
    config = {
        "api_key": get_env_var("AZURE_OPENAI_API_KEY"),
        "api_version": get_env_var("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
        "azure_endpoint": get_env_var(
            "AZURE_OPENAI_ENDPOINT", "https://ciscodev.openai.azure.com/"
        ),
        "deployment_name": get_env_var("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1"),
    }

    logger.debug("Azure OpenAI configuration loaded")
    return config


def is_azure_openai_key(api_key: str) -> bool:
    """Check if the API key is for Azure OpenAI."""
    if not api_key:
        return False
    # Azure OpenAI keys typically have different patterns
    is_azure = (
        api_key.startswith("4t68K9OW")
        or len(api_key) > 50
        or "azure" in api_key.lower()
    )

    logger.debug(f"API key identified as {'Azure' if is_azure else 'standard'} OpenAI")
    return is_azure


def get_tavily_api_key() -> Optional[str]:
    """Get Tavily API key from environment."""
    key = get_env_var("TAVILY_API_KEY")
    if key:
        logger.debug("Tavily API key found")
    else:
        logger.warning("Tavily API key not found in environment")
    return key


def get_gcs_bucket_name() -> Optional[str]:
    """Get GCS bucket name from environment."""
    bucket = get_env_var("GCS_BUCKET_NAME")
    if bucket:
        logger.debug(f"GCS bucket name found: {bucket}")
    else:
        logger.debug("GCS bucket name not found in environment")
    return bucket


def get_gcs_credentials_path() -> Optional[str]:
    """Get GCS credentials path from environment."""
    path = get_env_var("GCS_CREDENTIALS_PATH")
    if path:
        logger.debug(f"GCS credentials path found: {path}")
    else:
        logger.debug("GCS credentials path not found in environment")
    return path


def get_snowflake_config() -> dict:
    """Get Snowflake configuration from environment."""
    config = {
        "account": get_env_var("ACCOUNT"),
        "user": get_env_var("DEMO_USER"),
        "role": get_env_var("DEMO_USER_ROLE"),
        "warehouse": get_env_var("WAREHOUSE"),
        "database": get_env_var("DEMO_DATABASE"),
        "schema": get_env_var("DEMO_SCHEMA"),
        "host": get_env_var("HOST"),
        "rsa_private_key_path": get_env_var("RSA_PRIVATE_KEY_PATH"),
    }

    complete_config = all(config.values())
    logger.debug(
        f"Snowflake configuration loaded: {'complete' if complete_config else 'incomplete'}"
    )
    return config


def log_env_status():
    """Log the status of environment variables."""
    logger.info("Environment Variables Status:")
    logger.info(f"  📁 .env file loaded: {'✅ Yes' if _env_loaded else '❌ No'}")

    openai_key = get_openai_api_key()
    logger.info(
        f"  🔐 OpenAI API Key: {'✅ Available' if openai_key else '❌ Missing'}"
    )

    if openai_key:
        if is_azure_openai_key(openai_key):
            logger.info("  🔐 Azure OpenAI: ✅ Detected")
            azure_config = get_azure_openai_config()
            logger.info(
                f"  🔐 Azure Endpoint: {'✅ Available' if azure_config['azure_endpoint'] else '❌ Missing'}"
            )
        else:
            logger.info("  🔐 Standard OpenAI: ✅ Detected")

    logger.info(
        f"  🔐 Tavily API Key: {'✅ Available' if get_tavily_api_key() else '❌ Missing'}"
    )
    logger.info(
        f"  🔐 GCS Bucket: {'✅ Available' if get_gcs_bucket_name() else '❌ Missing'}"
    )
    logger.info(
        f"  🔐 GCS Credentials: {'✅ Available' if get_gcs_credentials_path() else '❌ Missing'}"
    )

    snowflake_config = get_snowflake_config()
    has_snowflake = all(snowflake_config.values())
    logger.info(
        f"  🔐 Snowflake Config: {'✅ Available' if has_snowflake else '❌ Incomplete'}"
    )


def print_env_status():
    """
    Print a comprehensive status of all environment variables.
    
    This function provides a visual summary of which environment variables
    are properly configured for the deep research system.
    """
    logger.info("🔑 Environment Variables Status:")
    logger.info("  📁 .env file loaded: %s", '✅ Yes' if _env_loaded else '❌ No')
    
    # Check OpenAI configuration
    openai_key = get_openai_api_key()
    logger.info("  🔐 OpenAI API Key: %s", '✅ Available' if openai_key else '❌ Missing')
    
    # Check if it's Azure OpenAI or standard OpenAI
    if openai_key:
        logger.info("  🔐 Azure OpenAI: %s", '✅ Detected' if openai_key else '❌ Missing')
        logger.info(
            "    📡 Azure Endpoint: %s", 
            '✅ Available' if get_azure_openai_config()['azure_endpoint'] else '❌ Missing'
        )
        logger.info("  🔐 Standard OpenAI: ✅ Detected")
        logger.info(
            "    📡 API Base: %s",
            get_azure_openai_config().get('azure_endpoint', 'https://api.openai.com/v1')
        )
        logger.info(
            "    🏷️  Model: %s",
            get_azure_openai_config().get('deployment_name', 'gpt-4')
        )
        logger.info(
            "    📊 Max Tokens: %s",
            get_azure_openai_config().get('api_version', 4000)
        )
    
    # Check other services
    tavily_key = get_tavily_api_key()
    logger.info("  🔐 Tavily API Key: %s", '✅ Available' if tavily_key else '❌ Missing')


def print_full_env_status():
    """
    Print a comprehensive status of all environment variables and configurations.
    
    This provides detailed information about all supported integrations and
    their configuration status.
    """
    logger.info("🔑 Environment Variables Status:")
    logger.info("  📁 .env file loaded: %s", '✅ Yes' if _env_loaded else '❌ No')
    
    # OpenAI Configuration
    openai_key = get_azure_openai_api_key()
    azure_config = get_azure_openai_config()
    logger.info("  🔐 Azure OpenAI API Key: %s", '✅ Available' if openai_key else '❌ Missing')
    logger.info("  🔐 Azure OpenAI Endpoint: %s", '✅ Available' if azure_config.get('api_base') else '❌ Missing')
    
    # Tavily Configuration  
    tavily_key = get_tavily_api_key()
    logger.info("  🔐 Tavily API Key: %s", '✅ Available' if tavily_key else '❌ Missing')
    
    # GCS Configuration
    gcs_bucket = get_gcs_bucket_name()
    gcs_credentials = get_gcs_credentials_json()
    logger.info("  🔐 GCS Bucket: %s", '✅ Available' if gcs_bucket else '❌ Missing')
    logger.info("  🔐 GCS Credentials: %s", '✅ Available' if gcs_credentials else '❌ Missing')
    
    # AWS Configuration
    has_aws = check_aws_config()
    logger.info("  🔐 AWS Config: %s", '✅ Available' if has_aws else '❌ Missing')
    
    # Langsmith Configuration
    langsmith_config = get_langsmith_config()
    logger.info("  🔐 Langsmith: %s", '✅ Available' if langsmith_config['api_key'] else '❌ Missing')
    
    # Cisco API Configuration
    has_cisco = check_cisco_config()
    logger.info("  🔐 Cisco API: %s", '✅ Available' if has_cisco else '❌ Missing')
    
    # Snowflake Configuration  
    has_snowflake = check_snowflake_config()
    logger.info("  🔐 Snowflake Config: %s", '✅ Available' if has_snowflake else '❌ Incomplete')





def get_aws_config() -> dict:
    """Get AWS configuration from environment."""
    config = {
        "access_key_id": get_env_var("AWS_ACCESS_KEY_ID"),
        "secret_access_key": get_env_var("AWS_SECRET_ACCESS_KEY"),
        "phoenix_api_key": get_env_var("PHOENIX_GPT_4o_API_APP_KEY")
    }
    
    complete_config = all([config["access_key_id"], config["secret_access_key"]])
    logger.debug(f"AWS configuration loaded: {'complete' if complete_config else 'incomplete'}")
    return config


def get_langsmith_config() -> dict:
    """Get Langsmith configuration from environment."""
    config = {
        "tracing": get_env_var("LANGSMITH_TRACING", "false").lower() == "true",
        "project": get_env_var("LANGSMITH_PROJECT", "sales_ai_assistant_dev"),
        "endpoint": get_env_var("LANGSMITH_ENDPOINT", "https://ai-insights.cisco.com/api/v1"),
        "api_key": get_env_var("LANGSMITH_API_KEY")
    }
    
    logger.debug(f"Langsmith configuration loaded: {'enabled' if config['api_key'] else 'disabled'}")
    return config


def get_gcs_credentials_json() -> Optional[str]:
    """Get GCS credentials as JSON string from environment."""
    # Try new variable first, then fallback to old one
    credentials_json = get_env_var("GCS_CREDENTIALS_JSON") or get_env_var("GOOGLE_CLOUD_CREDENTIALS")
    if credentials_json:
        logger.debug("GCS credentials JSON found")
    else:
        logger.debug("GCS credentials JSON not found in environment")
    return credentials_json


def get_updated_gcs_bucket_name() -> Optional[str]:
    """Get GCS bucket name from environment (updated)."""
    # Try multiple possible variable names
    bucket = (get_env_var("GOOGLE_CLOUD_STORAGE_BUCKET") or 
              get_env_var("GCS_BUCKET_NAME"))
    if bucket:
        logger.debug(f"GCS bucket name found: {bucket}")
    else:
        logger.debug("GCS bucket name not found in environment")
    return bucket


def get_cisco_api_config() -> dict:
    """Get Cisco API configuration from environment."""
    config = {
        "sso_client_id": get_env_var("SALES_AI_DD_SSO_CLIENT_ID"),
        "sso_client_secret": get_env_var("SALES_AI_DD_SSO_CLIENT_SECRET"),
        "app_key": get_env_var("SALES_AI_DD_APP_KEY"),
        "user_name": get_env_var("SALES_AI_DD_USER_NAME"),
        "user_id": get_env_var("SALES_AI_DD_USER_ID"),
        "api_endpoint": get_env_var("SALES_AI_DD_API_ENDPOINT"),
        "sso_token_url": get_env_var("SALES_AI_DD_SSO_TOKEN_URL"),
        "ragaas_key": get_env_var("SALES_AI_DD_RAGAAS_KEY")
    }
    
    complete_config = all([config["sso_client_id"], config["sso_client_secret"], config["api_endpoint"]])
    logger.debug(f"Cisco API configuration loaded: {'complete' if complete_config else 'incomplete'}")
    return config


def get_updated_tavily_api_key() -> Optional[str]:
    """Get Tavily API key from environment (updated)."""
    # Try both possible variable names
    key = get_env_var("SALES_AI_TAVILY_API_KEY") or get_env_var("TAVILY_API_KEY")
    if key:
        logger.debug("Tavily API key found")
    else:
        logger.warning("Tavily API key not found in environment")
    return key


def get_super_agent_config() -> dict:
    """Get Super Agent configuration from environment."""
    config = {
        "base_url": get_env_var("SUPER_AGENT_BASE_URL"),
        "user_id": get_env_var("SUPER_AGENT_USER_ID"),
        "session_id": get_env_var("SUPER_AGENT_SESSION_ID"),
        "verify_ssl": get_env_var("SUPER_AGENT_VERIFY_SSL", "true").lower() == "true",
        "debug": get_env_var("SUPER_AGENT_DEBUG", "false").lower() == "true"
    }
    
    complete_config = all([config["base_url"], config["user_id"]])
    logger.debug(f"Super Agent configuration loaded: {'complete' if complete_config else 'incomplete'}")
    return config


def get_updated_azure_openai_config() -> dict:
    """Get updated Azure OpenAI configuration from environment."""
    config = {
        "api_key": get_env_var("AZURE_OPENAI_API_KEY") or get_env_var("OPENAI_API_KEY"),
        "api_base": get_env_var("OPENAI_API_BASE") or get_env_var("AZURE_OPENAI_ENDPOINT"),
        "api_version": get_env_var("OPENAI_API_VERSION", "2025-01-01-preview"),
        "deployment_id": get_env_var("AZURE_DEPLOYMENT_ID", "gpt-4.1"),
        "deployment_name": get_env_var("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1"),
        "azure_endpoint": get_env_var("AZURE_OPENAI_ENDPOINT", "https://sales-ai-prod.openai.azure.com/"),
    }

    logger.debug("Updated Azure OpenAI configuration loaded")
    return config



def print_env_status():
    """Print the status of environment variables (updated for Azure deployment)."""
    logger.info("🔑 Environment Variables Status:")
    logger.info("  📁 .env file loaded: %s", '✅ Yes' if _env_loaded else '❌ No')

    # Azure OpenAI
    azure_config = get_updated_azure_openai_config()
    openai_key = azure_config.get('api_key')
    logger.info("  🔐 Azure OpenAI API Key: %s", '✅ Available' if openai_key else '❌ Missing')
    logger.info("  🔐 Azure OpenAI Endpoint: %s", '✅ Available' if azure_config.get('api_base') else '❌ Missing')

    # Tavily
    tavily_key = get_updated_tavily_api_key()
    logger.info("  🔐 Tavily API Key: %s", '✅ Available' if tavily_key else '❌ Missing')
    
    # GCS
    gcs_bucket = get_updated_gcs_bucket_name()
    gcs_credentials = get_gcs_credentials_json()
    logger.info("  🔐 GCS Bucket: %s", '✅ Available' if gcs_bucket else '❌ Missing')
    logger.info("  🔐 GCS Credentials: %s", '✅ Available' if gcs_credentials else '❌ Missing')
    
    # AWS
    aws_config = get_aws_config()
    has_aws = all([aws_config["access_key_id"], aws_config["secret_access_key"]])
    logger.info("  🔐 AWS Config: %s", '✅ Available' if has_aws else '❌ Missing')
    
    # Langsmith
    langsmith_config = get_langsmith_config()
    logger.info("  🔐 Langsmith: %s", '✅ Available' if langsmith_config['api_key'] else '❌ Missing')
    
    # Cisco API
    cisco_config = get_cisco_api_config()
    has_cisco = all([cisco_config["sso_client_id"], cisco_config["api_endpoint"]])
    logger.info("  🔐 Cisco API: %s", '✅ Available' if has_cisco else '❌ Missing')

    # Snowflake (keep existing)
    snowflake_config = get_snowflake_config()
    has_snowflake = all(snowflake_config.values())
    logger.info("  🔐 Snowflake Config: %s", '✅ Available' if has_snowflake else '❌ Incomplete')





def get_deep_research_folder() -> str:
    """Get the folder name for deep research reports."""
    folder = get_env_var("DEEP_RESEARCH_FOLDER", "deep-research-reports")
    logger.debug(f"Deep research folder: {folder}")
    return folder


def get_full_gcs_path(filename: str) -> str:
    """Get the full GCS path for a deep research report."""
    bucket = get_updated_gcs_bucket_name()
    folder = get_deep_research_folder()
    
    # Clean up filename and ensure proper path structure
    if not filename:
        filename = "report.txt"
    
    # Remove any leading slashes and ensure proper path
    filename = filename.lstrip('/')
    full_path = f"{folder}/{filename}"
    
    logger.debug(f"Full GCS path: gs://{bucket}/{full_path}")
    return full_path


if __name__ == "__main__":
    log_env_status()
