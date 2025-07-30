#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
News Research Agent

This module provides functionality to research companies and generate 
comprehensive reports based on news and web content. It integrates with 
Azure OpenAI, Tavily search, and Google Cloud Storage to create 
well-structured reports in multiple formats (Markdown, Word, JSON).

Key Features:
- Deep research using AI models with web search capabilities
- Report generation in multiple formats (Markdown, Word, JSON)
- Integration with Google Cloud Storage for file storage
- Customer metadata integration from Excel files
- Human-readable formatting with proper styling and structure
"""

# Standard library imports
import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
import uuid
from datetime import datetime
from typing import List, Union, Dict, Any
from urllib.parse import urlparse

# Third-party imports
import docx
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from dotenv import load_dotenv
from google.cloud import storage
from google.oauth2 import service_account
from langchain_openai import AzureChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage
import numpy as np
import aiohttp
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import httpx
import time

# Import the real open_deep_research functionality
from open_deep_research.deep_researcher import deep_researcher_builder
from open_deep_research.configuration import Configuration, SearchAPI
from open_deep_research.state import AgentInputState

# Load environment variables from .env file before any other imports
load_dotenv()

# Initialize memory saver first
memory = MemorySaver()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Set Google Cloud Storage Configuration
GCS_BUCKET_NAME = os.getenv("GCS_BUCKET_NAME")
GCS_FOLDER = os.getenv("GCS_FOLDER", "research_reports") 
GCS_CREDENTIALS_PATH = os.getenv("GCS_CREDENTIALS_PATH")
GCS_CREDENTIALS_JSON = os.getenv("GCS_CREDENTIALS_JSON") or os.getenv("GOOGLE_CLOUD_CREDENTIALS")
DEEP_RESEARCH_FOLDER = os.getenv("DEEP_RESEARCH_FOLDER", "deep-research-reports")

# Add retry configuration for network issues
NETWORK_RETRY_CONFIG = {
    'stop': stop_after_attempt(5),
    'wait': wait_exponential(multiplier=1, min=4, max=60),
    'retry': retry_if_exception_type((
        aiohttp.ClientError,
        httpx.ConnectError, 
        httpx.TimeoutException,
        httpx.ReadTimeout,
        httpx.ConnectTimeout,
        ConnectionError,
        OSError
    ))
}

@retry(**NETWORK_RETRY_CONFIG)
async def robust_api_call(api_func, *args, **kwargs):
    """Wrapper for API calls with robust retry logic."""
    try:
        return await api_func(*args, **kwargs)
    except Exception as e:
        logger = setup_deep_research_logging('network_retry')
        logger.warning(f"⚠️ Network error in API call: {str(e)[:200]}")
        logger.info("🔄 Retrying with exponential backoff...")
        raise

def _parse_gcs_credentials_json(credentials_json):
    """
    Robust JSON parsing for GCS credentials from environment variables.
    Handles common formatting issues like escaped newlines, control characters, etc.
    """
    import json
    import re
    
    # List of common fixes to try in order
    fixes = [
        # 1. Try parsing as-is first
        lambda x: x,
        
        # 2. Fix literal newlines in private_key (most common issue)
        lambda x: re.sub(r'"private_key":\s*"([^"]*)"', 
                        lambda m: f'"private_key": "{m.group(1).replace(chr(10), "\\n").replace(chr(13), "")}"', x),
        
        # 3. Fix escaped newlines (another common issue)
        lambda x: x.replace('\\\\n', '\\n'),
        
        # 4. Fix double-escaped newlines  
        lambda x: x.replace('\\\\\\\\n', '\\n'),
        
        # 5. Remove control characters except for properly escaped newlines
        lambda x: re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', x),
        
        # 6. Fix escaped quotes
        lambda x: x.replace('\\"', '"'),
        
        # 7. Strip whitespace and ensure proper JSON format
        lambda x: x.strip(),
        
        # 8. Remove any BOM (Byte Order Mark)
        lambda x: x.lstrip('\ufeff'),
        
        # 9. More aggressive private key newline fixing
        lambda x: re.sub(r'"private_key":\s*"([^"]*)"', 
                        lambda m: f'"private_key": "{re.sub(r"[\\r\\n]+", "\\n", m.group(1))}"', x),
    ]
    
    original_json = credentials_json
    
    for i, fix_func in enumerate(fixes):
        try:
            # Apply current fix
            fixed_json = fix_func(original_json)
            
            # Try to parse
            credentials_info = json.loads(fixed_json)
            
            # Validate it has required fields
            required_fields = ['type', 'project_id', 'private_key', 'client_email']
            missing_fields = [field for field in required_fields if field not in credentials_info]
            
            if missing_fields:
                logger.warning(f"GCS credentials missing required fields: {missing_fields}")
                continue
                
            logger.info(f"✅ Successfully parsed GCS credentials (using fix #{i+1})")
            return credentials_info
            
        except json.JSONDecodeError as e:
            if i == len(fixes) - 1:  # Last attempt
                logger.error(f"Failed to parse GCS credentials after all attempts: {str(e)}")
                logger.error(f"Credential string length: {len(original_json)}")
                logger.error(f"Error position: character {e.pos}")
                # Show a small snippet around the error
                start = max(0, e.pos - 20)
                end = min(len(original_json), e.pos + 20)
                snippet = original_json[start:end]
                logger.error(f"Content around error: ...{snippet}...")
                return None
            continue
        except Exception as e:
            logger.error(f"Unexpected error in GCS credential parsing: {str(e)}")
            return None
    
    return None

def get_gcs_client():
    """Get Google Cloud Storage client."""
    try:
        # Try JSON credentials from environment variable first
        if GCS_CREDENTIALS_JSON:
            logger.info("Loading GCS credentials from environment variable...")
            
            credentials_info = _parse_gcs_credentials_json(GCS_CREDENTIALS_JSON)
            if not credentials_info:
                logger.error("Failed to parse GCS credentials JSON from environment variable")
                return None
            
            # Create credentials and client
            credentials = service_account.Credentials.from_service_account_info(credentials_info)
            logger.info("✅ Successfully created GCS client with parsed credentials")
            return storage.Client(credentials=credentials, project=credentials_info.get('project_id'))
                
        elif GCS_CREDENTIALS_PATH and os.path.exists(GCS_CREDENTIALS_PATH):
            # Use service account key file
            logger.info(f"Using GCS credentials from file: {GCS_CREDENTIALS_PATH}")
            credentials = service_account.Credentials.from_service_account_file(GCS_CREDENTIALS_PATH)
            return storage.Client(credentials=credentials)
        else:
            logger.warning("No GCS credentials configured (GCS_CREDENTIALS_JSON or GCS_CREDENTIALS_PATH)")
            logger.info("Skipping GCS uploads - files will be generated locally only")
            return None
            
    except Exception as e:
        logger.error(f"Failed to initialize GCS client: {str(e)}")
        logger.warning("Continuing without GCS uploads...")
        return None

def get_temp_dir():
    """Get or create temporary directory for file processing."""
    temp_dir = tempfile.mkdtemp(prefix="deep_research_")
    return temp_dir

def upload_to_gcs(local_file_path: str, gcs_file_path: str) -> str:
    """Upload a file to Google Cloud Storage and return the best access URL."""
    if not GCS_BUCKET_NAME:
        logger.warning("GCS_BUCKET_NAME not configured, skipping upload")
        return None

    try:
        client = get_gcs_client()
        if not client:
            return None

        bucket = client.bucket(GCS_BUCKET_NAME)
        blob = bucket.blob(gcs_file_path)

        # Upload the file
        blob.upload_from_filename(local_file_path)
        logger.info(f"File uploaded to GCS: gs://{GCS_BUCKET_NAME}/{gcs_file_path}")

        # For Word documents and other non-web files, generate a signed URL for better access
        file_extension = gcs_file_path.lower().split('.')[-1]
        
        if file_extension in ['docx', 'doc', 'pdf', 'xlsx', 'pptx']:
            # Generate a signed URL that's valid for 7 days
            from datetime import timedelta
            signed_url = blob.generate_signed_url(
                expiration=timedelta(days=7),
                method='GET'
            )
            logger.info(f"Generated signed URL for {file_extension.upper()}: {signed_url}")
            return signed_url
        else:
            # For markdown and JSON files, try to make public and return public URL
            try:
                blob.make_public()
                public_url = blob.public_url
                logger.info(f"File made public: {public_url}")
                return public_url
            except Exception as acl_error:
                # If making public fails, fall back to signed URL
                if "uniform bucket-level access" in str(acl_error).lower():
                    logger.info("Bucket has uniform access enabled - generating signed URL instead")
                else:
                    logger.warning(f"Could not make blob public: {acl_error}")
                
                # Generate signed URL as fallback
                from datetime import timedelta
                signed_url = blob.generate_signed_url(
                    expiration=timedelta(days=7),
                    method='GET'
                )
                logger.info(f"Generated signed URL as fallback: {signed_url}")
                return signed_url

    except Exception as e:
        logger.error("Failed to upload file to GCS: %s", str(e))
        return None

# Initialize LLM client - supports both local SmolLM3 and Azure OpenAI
try:
    from deep_research.models.model_factory import create_research_model
    llm = create_research_model()
    logger.info(f"✅ Initialized LLM: {llm._llm_type}")
except ImportError:
    # Fallback to Azure OpenAI if local models not available
    from langchain_openai import AzureChatOpenAI
    llm = AzureChatOpenAI(
        azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4.1"),
        openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", 
                                 "https://sales-ai-prod.openai.azure.com"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        openai_api_type="azure"
    )
    logger.info("✅ Initialized Azure OpenAI (fallback mode)")

# Configure the graph with the Azure OpenAI client (simplified)
# Note: This will be set up only when needed for research
graph = None

# Remove duplicate reports directory creation
# REPORTS_DIR = "reports"
# os.makedirs(REPORTS_DIR, exist_ok=True)

async def research_topic(
    topic: str,
    urls: Union[str, List[str]] = None,
    tavily_days_back: int = 365, 
    max_search_depth: int = 3,
    writer_provider: str = "azure_openai",
    writer_model: str = "gpt-4.1",
    planner_provider: str = "azure_openai",
    planner_model: str = "gpt-4.1"
):
    """
    Research a topic using the real open_deep_research functionality.
    Returns an async generator that yields events from the research process.
    """
    # Convert single URL to list
    if isinstance(urls, str):
        urls = [urls]
    
    logger.info(f"Starting deep research on: {topic}")
    
    try:
        # Create the research configuration
        config = {
            "configurable": {
                # Model configurations for different components - use gpt-4.1 for all
                "model": f"{writer_provider}:{writer_model}",
                "summarization_model": f"{writer_provider}:{writer_model}",  # Use same model
                "research_model": f"{writer_provider}:{writer_model}",
                "compression_model": f"{writer_provider}:{writer_model}",  # Use same model
                "final_report_model": f"{writer_provider}:{writer_model}",
                
                # API key for Azure OpenAI
                "api_key": os.getenv("AZURE_OPENAI_API_KEY"),
                
                # Search configuration
                "search_api": SearchAPI.TAVILY.value,
                "tavily_api_key": os.getenv("TAVILY_API_KEY"),
                
                # Research parameters
                "allow_clarification": False,  # Skip clarification for automated workflow
                "max_researcher_iterations": 2,
                "max_react_tool_calls": 5,
                "max_concurrent_research_units": 3,
                "max_structured_output_retries": 3,
            }
        }
        
        # Prepare the input state
        input_state = AgentInputState(
            messages=[HumanMessage(content=topic)]
        )
        
        # Configure deep research using environment variables (the correct approach)
        import os as os_module
        
        # Check if Tavily API key is set
        tavily_key = os_module.getenv('TAVILY_API_KEY')
        if tavily_key:
            logger.info(f"✅ Tavily API key is configured (ends with: ...{tavily_key[-4:]})")
        else:
            logger.warning("⚠️ TAVILY_API_KEY environment variable not found")
        
        # Set environment variables for open_deep_research configuration
        # Based on official open_deep_research documentation
        logger.info("Configuring open_deep_research to use Tavily for enhanced research...")
        os_module.environ['SEARCH_API'] = 'tavily'  # Use Tavily as search provider
        
        # Additional optional configurations for better research
        if 'MAX_RESEARCHER_ITERATIONS' not in os_module.environ:
            os_module.environ['MAX_RESEARCHER_ITERATIONS'] = '6'
        if 'MAX_REACT_TOOL_CALLS' not in os_module.environ:
            os_module.environ['MAX_REACT_TOOL_CALLS'] = '15'
        
        logger.info("📊 Environment configured: SEARCH_API=tavily, enhanced iterations and tool calls")
        
        # Compile the deep research graph
        logger.info("Compiling deep research graph with Tavily search...")
        deep_researcher = deep_researcher_builder.compile()
        
        # Enable debug logging for open_deep_research to see Tavily queries
        logging.getLogger('open_deep_research').setLevel(logging.DEBUG)
        logging.getLogger('tavily').setLevel(logging.DEBUG)
        
        # Run the deep research
        logger.info("Invoking deep research agent with Tavily...")
        
        # Use invoke instead of stream for now to get the final result
        result = await deep_researcher.ainvoke(input_state, config=config)
        
        # Extract the final report from the result
        final_report = result.get("final_report", "")
        
        if final_report:
            logger.info(f"Deep research completed, report length: {len(final_report)}")
            
            # Yield the final report event in the expected format
            yield {
                "compile_final_report": {
                    "final_report": final_report
                }
            }
        else:
            logger.warning("No final report generated from deep research")
            # Fallback report
            yield {
                "compile_final_report": {
                    "final_report": f"# Research Report on {topic}\n\nDeep research was initiated but did not generate a complete report. This may be due to configuration issues or API limitations."
                }
            }
        
    except Exception as e:
        logger.error(f"Error during deep research: {str(e)}")
        logger.error(f"Error type: {type(e).__name__}")
        
        # Provide a fallback report with error information
        fallback_report = f"""# Research Report on {topic}

## Error During Research

An error occurred while conducting deep research:

**Error Type**: {type(e).__name__}
**Error Message**: {str(e)}

## Troubleshooting

1. Check that TAVILY_API_KEY is properly configured in your .env file
2. Verify AZURE_OPENAI_API_KEY is valid and has sufficient quota
3. Ensure all required dependencies are installed
4. Review the logs for more detailed error information

This is a fallback report generated when the full deep research process encounters issues.
"""
        
        yield {
            "compile_final_report": {
                "final_report": fallback_report
            }
        }

def standardize_sources_in_markdown(markdown_content: str) -> str:
    """
    Standardize source formatting in markdown content to use [number] format consistently.
    This helps avoid formatting issues when converting to Word documents.
    """
    lines = markdown_content.split('\n')
    result_lines = []
    in_sources_section = False
    source_counter = 0
    
    for line in lines:
        # Check if we're entering a sources section
        if line.strip() == "### Sources" or line.strip() == "Sources":
            in_sources_section = True
            source_counter = 0  # Reset counter for each sources section
            result_lines.append(line)
        # Check if we're leaving a sources section (new heading)
        elif in_sources_section and (line.startswith('#') or (len(result_lines) > 0 and result_lines[-1].strip() == "" and line.strip() == "")):
            in_sources_section = False
            result_lines.append(line)
        # Process source lines
        elif in_sources_section and line.strip():
            source_counter += 1
            
            # Check different source formats and standardize
            if line.strip().startswith('[') and ']:' in line:
                # Format: [1]: URL - extract URL and reformat
                source_parts = line.split(']: ', 1)
                if len(source_parts) == 2:
                    url = source_parts[1]
                    result_lines.append(f"[{source_counter}]: {url}")
                else:
                    result_lines.append(line)  # Keep as is if format is unexpected
            elif line.strip()[0].isdigit() and '. ' in line:
                # Format: 1. URL - extract URL and reformat
                source_parts = line.split('. ', 1)
                if len(source_parts) == 2:
                    url = source_parts[1]
                    result_lines.append(f"[{source_counter}]: {url}")
                else:
                    result_lines.append(line)  # Keep as is if format is unexpected
            else:
                # Other format, just add bracketed number
                result_lines.append(f"[{source_counter}]: {line.strip()}")
        else:
            result_lines.append(line)
    
    return '\n'.join(result_lines)

def save_markdown_report(url: str, content: str, topic: str, customer_name: str = None, customer_metadata: dict = None, 
                         file_prefix=None, report_title_prefix=None):
    """
    Save the research report in multiple formats and upload to Google Cloud Storage.
    
    This function:
    1. Creates a temporary directory for storing files
    2. Generates formatted Markdown content
    3. Converts content to Word document format
    4. Creates a structured JSON representation of the report
    5. Uploads all files to Google Cloud Storage
    
    Args:
        url (str): The URL of the company website that was researched
        content (str): The raw research content (markdown formatted)
        topic (str): The research topic that was used
        customer_name (str, optional): The name of the customer
        customer_metadata (dict, optional): Customer metadata from Excel file
        file_prefix (str, optional): Custom prefix for filenames (e.g., "OUTCOMES", "NEWS")
        report_title_prefix (str, optional): Custom prefix for report titles
        
    Returns:
        dict: A dictionary containing GCS URLs for the uploaded files, or None if upload failed
    """
    temp_dir = None
    try:
        # Create a temporary directory for storing files before uploading to GCS
        temp_dir = get_temp_dir()
        logger.info(f"Created temporary directory: {temp_dir}")
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        company_name = extract_company_name(url, customer_name)
        base_filename = _generate_base_filename(url, customer_name, timestamp, file_prefix, customer_metadata)
        logger.info(f"Generated base filename: {base_filename}")
        
        # Prepare file paths
        md_file_path = os.path.join(temp_dir, f"{base_filename}.md")
        json_file_path = os.path.join(temp_dir, f"{base_filename}.json")
        docx_file_path = os.path.join(temp_dir, f"{base_filename}.docx")
        
        # Generate markdown content with proper formatting
        markdown_content = _create_formatted_markdown(url, content, company_name, report_title_prefix)
        
        # Generate filename with prefix
        prefix = file_prefix if file_prefix else "OUTCOMES"
        if not prefix.endswith('_'):
            prefix = f"{prefix}_"
        
        # Save the markdown file to temporary directory
        with open(md_file_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        logger.info(f"Markdown report saved to temporary file: {md_file_path}")
        
        # Generate and save JSON report
        save_json_report(markdown_content, json_file_path, url, topic, customer_name, company_name, customer_metadata)
        logger.info(f"JSON report saved to temporary file: {json_file_path}")
        
        # Convert to Word document
        try:
            # Set document title based on whether report_title_prefix already contains "Report"
            title_prefix = report_title_prefix if report_title_prefix else "Research"
            if "Report" in title_prefix:
                document_title = f"{title_prefix} on {company_name}"
            else:
                document_title = f"{title_prefix} Report on {company_name}"
                
            markdown_to_word(markdown_content, docx_file_path, document_title)
            logger.info(f"Word document saved to temporary file: {docx_file_path}")
        except Exception as e:
            logger.error(f"Error converting to Word: {str(e)}")
            docx_file_path = None
        
        # Upload all files to Google Cloud Storage
        result = _upload_files_to_gcs(md_file_path, json_file_path, docx_file_path)
        
        if not result:
            logger.error("No files were successfully uploaded to GCS")
            return None
            
        return result
    except Exception as e:
        logger.error(f"Error saving and uploading report: {str(e)}")
        return None
    finally:
        # Clean up temporary directory
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
                logger.info(f"Cleaned up temporary directory: {temp_dir}")
            except Exception as e:
                logger.error(f"Error cleaning up temporary directory: {str(e)}")

def _generate_base_filename(url: str, customer_name: str, timestamp: str, file_prefix: str = None, customer_metadata: dict = None):
    """Generate a base filename for the report files."""
    # Use re module for sanitization (imported at module level)
    
    def sanitize_filename_component(filename: str, max_length: int = 200) -> str:
        """Sanitize a filename component by removing invalid characters and truncating length."""
        if not filename:
            return "untitled"

        # Remove or replace invalid characters
        # Windows invalid characters: < > : " | ? * \ /
        # Also remove control characters
        invalid_chars = r'[<>:"|?*\\/\x00-\x1f\x7f]'
        sanitized = re.sub(invalid_chars, "_", filename)

        # Remove leading/trailing whitespace and dots
        sanitized = sanitized.strip(" .")

        # Truncate to max length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]

        # Ensure filename is not empty
        if not sanitized:
            return "untitled"

        return sanitized
    
    # Use custom file prefix if provided, otherwise use default
    prefix = file_prefix if file_prefix else "OUTCOMES"
    # Ensure prefix ends with underscore
    if not prefix.endswith('_'):
        prefix = f"{prefix}_"
    
    # Check if sanitized filename is provided in metadata (preferred)
    if customer_metadata and 'sanitized_filename' in customer_metadata:
        safe_name = customer_metadata['sanitized_filename']
        return f"{prefix}{safe_name}_{timestamp}"
    elif customer_name:
        # Use customer name from input CSV and sanitize it properly
        safe_name = sanitize_filename_component(customer_name)
        return f"{prefix}{safe_name}_{timestamp}"
    else:
        # Fallback to URL if customer name not provided
        parsed_url = urlparse(url)
        domain = parsed_url.netloc
        if domain.startswith('www.'):
            domain = domain[4:]  # Remove 'www.' prefix
        safe_domain = sanitize_filename_component(domain)
        return f"{prefix}{safe_domain}_{timestamp}"

def _create_formatted_markdown(url: str, content: str, company_name: str, report_title_prefix: str = None):
    """Create properly formatted markdown content for the report."""
    # Use custom report title prefix if provided
    title_prefix = report_title_prefix if report_title_prefix else "Research"
    
    # Check if title_prefix already contains "Report" to avoid duplication
    if "Report" in title_prefix:
        markdown_content = f"# {title_prefix} on {company_name}\n\n"
    else:
        markdown_content = f"# {title_prefix} Report on {company_name}\n\n"
    
    markdown_content += f"*Generated on {datetime.now().strftime('%B %d, %Y')}*\n\n"
    markdown_content += f"## URL: {url}\n\n"
    
    # Check if the content already has an Introduction section
    if not "# Introduction" in content and not "## Introduction" in content:
        markdown_content += f"# Introduction\n\n"
        markdown_content += f"This report focuses specifically on {company_name}, analyzing recent news about the company's operations, strategic initiatives, and IT priorities. "
        markdown_content += f"The analysis concentrates on {company_name}'s specific IT challenges, pain points, and desired outcomes, "
        markdown_content += f"providing insights into their technology investments and digital transformation efforts.\n\n"
    
    markdown_content += content
    return markdown_content



def _upload_files_to_gcs(md_file_path: str, json_file_path: str, docx_file_path: str = None):
    """Upload generated files to Google Cloud Storage and return URLs."""
    result = {}
    upload_success = False
    
    # Use the configured folder from environment
    folder_path = DEEP_RESEARCH_FOLDER or GCS_FOLDER
    
    # Upload markdown file to GCS
    if os.path.exists(md_file_path):
        gcs_md_path = f"{folder_path}/{os.path.basename(md_file_path)}"
        md_url = upload_to_gcs(md_file_path, gcs_md_path)
        if md_url:
            result["markdown_gcs_url"] = md_url
            upload_success = True
        else:
            logger.error(f"Failed to upload markdown file to GCS: {md_file_path}")
    else:
        logger.error(f"Markdown file does not exist: {md_file_path}")
        
    # Upload JSON file to GCS
    if os.path.exists(json_file_path):
        gcs_json_path = f"{folder_path}/{os.path.basename(json_file_path)}"
        json_url = upload_to_gcs(json_file_path, gcs_json_path)
        if json_url:
            result["json_gcs_url"] = json_url
            upload_success = True
        else:
            logger.error(f"Failed to upload JSON file to GCS: {json_file_path}")
    else:
        logger.error(f"JSON file does not exist: {json_file_path}")
        
    # Upload Word document to GCS if available
    if docx_file_path and os.path.exists(docx_file_path):
        gcs_docx_path = f"{folder_path}/{os.path.basename(docx_file_path)}"
        docx_url = upload_to_gcs(docx_file_path, gcs_docx_path)
        if docx_url:
            result["docx_gcs_url"] = docx_url
            upload_success = True
        else:
            logger.error(f"Failed to upload Word document to GCS: {docx_file_path}")
    elif docx_file_path:
        logger.error(f"Word document does not exist: {docx_file_path}")
    
    return result if upload_success else None

def convert_to_json_serializable(obj):
    """Convert pandas/numpy data types to JSON-serializable Python types."""
    if pd.isna(obj):
        return None
    elif isinstance(obj, (np.integer, pd.Int64Dtype)):
        return int(obj)
    elif isinstance(obj, (np.floating, float)):
        return float(obj)
    elif isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    elif isinstance(obj, (np.str_, str)):
        return str(obj)
    elif isinstance(obj, dict):
        return {key: convert_to_json_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_json_serializable(item) for item in obj]
    else:
        return obj

def save_json_report(markdown_content: str, output_path: str, url: str, topic: str, 
                    customer_name: str = None, company_name: str = None, customer_metadata: dict = None):
    """
    Parse the markdown report into sections and save as a JSON file with metadata.
    Each section is chunked and tagged with appropriate metadata.
    Sources are attached as metadata to their parent sections rather than as separate sections.
    """
    if not company_name and customer_name:
        company_name = extract_company_name(url, customer_name)
    elif not company_name:
        company_name = extract_company_name(url)
    
    # Common metadata for all sections
    common_metadata = {
        "url": url,
        "topic": topic,
        "customer_name": customer_name,
        "company_name": company_name,
        "generation_date": datetime.now().isoformat(),
    }
    
    # Primary key - SAVM_ID
    primary_key = None
    
    # Add Excel metadata if available
    if customer_metadata:
        # Convert pandas/numpy types to JSON-serializable types
        serializable_metadata = convert_to_json_serializable(customer_metadata)
        
        # Include only the original column names (all caps)
        for key, value in serializable_metadata.items():
            # Only add the original column name (which is typically all caps)
            common_metadata[key] = value
            
            # Set SAVM_ID as primary key if available
            if key == 'SAVM_ID':
                primary_key = value
    
    # Parse the markdown content into sections
    sections = []
    
    # Use regex to find all headings and their content
    heading_pattern = re.compile(r'(#+)\s+(.*?)\n(.*?)(?=\n#+\s+|$)', re.DOTALL)
    matches = heading_pattern.findall(markdown_content)
    
    # Track the current parent section for attaching sources
    current_parent_section = None
    
    for level, title, content in matches:
        # Check if this is a sources section
        is_sources_section = "sources" in title.lower()
        
        # If this is a sources section, attach it to the previous section and skip creating a new section
        if is_sources_section and current_parent_section is not None and isinstance(current_parent_section, dict):
            # Extract URLs from the sources section
            urls = re.findall(r'https?://[^\s\]]+', content)
            # Type-safe assignment to parent section
            current_parent_section["sources"] = urls  # Dict assignment verified by isinstance check above
            continue
        
        # Determine section type based on title
        section_type = "other"
        if "introduction" in title.lower():
            section_type = "introduction"
        elif "company news" in title.lower():
            section_type = "company_news"
        elif "it priorities" in title.lower() or "digital transformation" in title.lower():
            section_type = "it_priorities"
        
        # Create section object with minimal metadata - no duplication
        section = {
            "id": str(uuid.uuid4()),  # Unique identifier for each section
            "level": len(level),  # Number of # characters
            "title": title.strip(),
            "content": content.strip(),
            "section_type": section_type
        }
        
        # Add the section to our list
        sections.append(section)
        current_parent_section = section
    

    
    # Create the final JSON structure with SAVM_ID as primary key
    json_data = {
        "id": primary_key,  # Use SAVM_ID as the primary key
        "metadata": common_metadata,
        "sections": sections
    }
    
    # Save to JSON file
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(json_data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Simple JSON report saved to temporary file: {output_path}")
    return output_path

def markdown_to_word(markdown_content: str, output_path: str, title: str):
    """Convert markdown content to a well-formatted Word document."""
    # Create a new Document
    doc = Document()
    
    # Set document properties
    doc.core_properties.title = title
    doc.core_properties.author = "Research Agent"
    
    # Split the markdown content into sections for better processing
    sections = []
    current_section = {"heading": None, "content": [], "sources": []}
    lines = markdown_content.split('\n')
    in_sources_section = False
    
    # First pass: organize content into sections
    for line in lines:
        if line.startswith('# ') or line.startswith('## '):
            # New main section
            if current_section["heading"]:
                sections.append(current_section)
            current_section = {"heading": line, "content": [], "sources": []}
            in_sources_section = False
        elif line.startswith('### Sources') or line.startswith('Sources'):
            # Start of sources section
            in_sources_section = True
            # Don't add this line to content
        elif in_sources_section and line.strip():
            # This is a source line, add to sources
            current_section["sources"].append(line.strip())
        elif line.strip() and current_section["heading"]:
            # Regular content
            current_section["content"].append(line)
            
    # Add the last section if it exists
    if current_section["heading"]:
        sections.append(current_section)
    

    
    # Second pass: write to Word document
    for section in sections:
        # Add section heading
        if section["heading"].startswith('# '):
            p = doc.add_paragraph()
            heading_text = section["heading"].replace('# ', '')
            run = p.add_run(heading_text)
            run.bold = True
            run.font.size = Pt(16)
            p.style = 'Heading 1'
            
            # Center the title if it's the main report title (check multiple formats)
            if "report on" in heading_text.lower() or heading_text.lower() == title.lower():
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                # Add date under the title
                date_paragraph = doc.add_paragraph()
                date_run = date_paragraph.add_run(f"Generated on {datetime.now().strftime('%B %d, %Y')}")
                date_run.italic = True
                date_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                # Add a separator
                doc.add_paragraph()
        elif section["heading"].startswith('## '):
            p = doc.add_paragraph()
            heading_text = section["heading"].replace('## ', '')
            run = p.add_run(heading_text)
            run.bold = True
            run.font.size = Pt(14)
            p.style = 'Heading 2'
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        

            # Process content with special handling for tables and numbered lists
            i = 0
            in_table = False
            table_rows = []
            
            while i < len(section["content"]):
                line = section["content"][i].strip()
                
                # Check for table header or separator
                if line.startswith('|') and line.endswith('|'):
                    # This might be a table row
                    if not in_table:
                        # Start of a new table
                        in_table = True
                        table_rows = [line]
                    else:
                        # Continue existing table
                        table_rows.append(line)
                    i += 1
                    continue
                elif in_table and not line:
                    # End of table (empty line after table)
                    # Process the collected table rows
                    if len(table_rows) >= 3:  # Need at least header, separator, and one data row
                        # Create Word table
                        # First, parse the table structure
                        header_row = table_rows[0]
                        columns = [col.strip() for col in header_row.split('|')[1:-1]]  # Remove first and last empty elements
                        num_columns = len(columns)
                        
                        # Create table with appropriate number of rows and columns
                        table = doc.add_table(rows=len(table_rows) - 1, cols=num_columns)  # -1 to exclude separator row
                        table.style = 'Table Grid'
                        
                        # Process each row (skip the separator row)
                        row_idx = 0
                        for table_row in [table_rows[0]] + table_rows[2:]:  # Header + data rows (skip separator)
                            cells = [cell.strip() for cell in table_row.split('|')[1:-1]]
                            for col_idx, cell_content in enumerate(cells):
                                if col_idx < num_columns:  # Ensure we don't exceed the number of columns
                                    table.cell(row_idx, col_idx).text = cell_content
                            row_idx += 1
                    
                    # Reset table state
                    in_table = False
                    table_rows = []
                    i += 1
                    continue
                elif in_table:
                    # We're in a table but this line doesn't match table format
                    # End the table and process this line normally
                    if len(table_rows) >= 3:
                        # Create Word table as above
                        header_row = table_rows[0]
                        columns = [col.strip() for col in header_row.split('|')[1:-1]]
                        num_columns = len(columns)
                        
                        table = doc.add_table(rows=len(table_rows) - 1, cols=num_columns)
                        table.style = 'Table Grid'
                        
                        row_idx = 0
                        for table_row in [table_rows[0]] + table_rows[2:]:
                            cells = [cell.strip() for cell in table_row.split('|')[1:-1]]
                            for col_idx, cell_content in enumerate(cells):
                                if col_idx < num_columns:
                                    table.cell(row_idx, col_idx).text = cell_content
                            row_idx += 1
                    
                    # Reset table state
                    in_table = False
                    table_rows = []
                    # Don't increment i, process this line normally
                elif line == "":
                    # Empty line
                    doc.add_paragraph()
                    i += 1
                elif line.startswith('### '):
                    # Subheading
                    p = doc.add_paragraph()
                    run = p.add_run(line.replace('### ', ''))
                    run.bold = True
                    run.font.size = Pt(12)
                    p.style = 'Heading 3'
                    i += 1
                elif line.startswith('- ') or line.startswith('* '):
                    # Bullet point
                    p = doc.add_paragraph(line.replace('- ', '').replace('* ', ''), style='List Bullet')
                    i += 1
                elif re.match(r'^\d+\.\s', line):
                    # Regular numbered list item
                    match = re.match(r'(\d+)\.?\s*(.*)', line.strip())
                    if match:
                        _, text = match.groups()  # number not used, only need text
                        p = doc.add_paragraph(text.strip(), style='List Number')
                    else:
                        doc.add_paragraph(line)
                    i += 1
                else:
                    # Regular paragraph
                    p = doc.add_paragraph()
                    
                    # Handle markdown formatting
                    if '**' in line:
                        parts = line.split('**')
                        for j, part in enumerate(parts):
                            if j % 2 == 0:  # Regular text
                                p.add_run(part)
                            else:  # Bold text
                                p.add_run(part).bold = True
                    elif '*' in line and not line.startswith('*'):
                        parts = line.split('*')
                        for j, part in enumerate(parts):
                            if j % 2 == 0:  # Regular text
                                p.add_run(part)
                            else:  # Italic text
                                p.add_run(part).italic = True
                    else:
                        p.add_run(line)
                    
                    i += 1
            
            # Check if we ended with a table
            if in_table and len(table_rows) >= 3:
                # Create Word table
                header_row = table_rows[0]
                columns = [col.strip() for col in header_row.split('|')[1:-1]]
                num_columns = len(columns)
                
                table = doc.add_table(rows=len(table_rows) - 1, cols=num_columns)
                table.style = 'Table Grid'
                
                row_idx = 0
                for table_row in [table_rows[0]] + table_rows[2:]:
                    cells = [cell.strip() for cell in table_row.split('|')[1:-1]]
                    for col_idx, cell_content in enumerate(cells):
                        if col_idx < num_columns:
                            table.cell(row_idx, col_idx).text = cell_content
                    row_idx += 1
        
        # Add sources if present
        if section["sources"]:
            # Add Sources heading
            p = doc.add_paragraph()
            run = p.add_run("Sources")
            run.bold = True
            run.font.size = Pt(12)
            p.style = 'Heading 3'
            
            # Collect and process sources
            for i, source in enumerate(section["sources"]):
                # Create a new paragraph for each source
                p = doc.add_paragraph()
                
                # Handle different source formats and remove duplicate numbering
                source_clean = source.strip()
                
                # Pattern 1: [37]: [37] Title URL - most common format
                if source_clean.startswith('[') and ']:' in source_clean:
                    # Split on the first ]: to separate reference from content
                    split_pos = source_clean.find(']: ')
                    if split_pos != -1:
                        ref_part = source_clean[:split_pos]  # "[37"
                        content_part = source_clean[split_pos + 3:].strip()  # "[37] Title URL"
                        
                        # Extract reference number
                        ref_match = re.match(r'\[(\d+)', ref_part)
                        if ref_match:
                            ref_number = ref_match.group(1)
                            
                            # Add the clean reference number
                            p.add_run(f"[{ref_number}]: ")
                            
                            # Remove any duplicate reference number from content
                            # Try multiple patterns to catch different formats
                            cleaned_content = content_part
                            
                            # Pattern: [37] Title URL
                            duplicate_pattern1 = f'^\\[{ref_number}\\]\\s*(.*)'
                            match1 = re.match(duplicate_pattern1, cleaned_content)
                            if match1:
                                cleaned_content = match1.group(1).strip()
                            
                            # Pattern: 37. Title URL  
                            duplicate_pattern2 = f'^{ref_number}\\.\\s*(.*)'
                            match2 = re.match(duplicate_pattern2, cleaned_content)
                            if match2:
                                cleaned_content = match2.group(1).strip()
                            
                            # Pattern: 37 Title URL (without punctuation)
                            duplicate_pattern3 = f'^{ref_number}\\s+(.*)'
                            match3 = re.match(duplicate_pattern3, cleaned_content)
                            if match3:
                                cleaned_content = match3.group(1).strip()
                            
                            # Now process the cleaned content for URLs and formatting
                            url_match = re.search(r'https?://\S+', cleaned_content)
                            if url_match:
                                url = url_match.group(0)
                                before_url = cleaned_content[:url_match.start()].strip()
                                after_url = cleaned_content[url_match.end():].strip()
                                
                                # Add any text before the URL (title, description, etc.)
                                if before_url:
                                    p.add_run(before_url + " ")
                                
                                # Add the URL as a hyperlink
                                add_hyperlink(p, url, url, '0000FF', True)
                                
                                # Add any text after the URL
                                if after_url:
                                    p.add_run(" " + after_url)
                            else:
                                # No URL found, just add the cleaned content
                                p.add_run(cleaned_content)
                elif source.strip()[0].isdigit() and '. ' in source:
                    # Format: 37. [37] Title URL - numbered format
                    source_parts = source.split('. ', 1)
                    if len(source_parts) == 2:
                        ref_num = source_parts[0]
                        content_part = source_parts[1].strip()
                        
                        # Add the clean reference number
                        p.add_run(f"[{ref_num}]: ")
                        
                        # Remove any duplicate reference number from content
                        # Try multiple patterns to catch different formats
                        cleaned_content = content_part
                        
                        # Pattern: [37] Title URL
                        duplicate_pattern1 = f'^\\[{ref_num}\\]\\s*(.*)'
                        match1 = re.match(duplicate_pattern1, cleaned_content)
                        if match1:
                            cleaned_content = match1.group(1).strip()
                        
                        # Pattern: 37. Title URL  
                        duplicate_pattern2 = f'^{ref_num}\\.\\s*(.*)'
                        match2 = re.match(duplicate_pattern2, cleaned_content)
                        if match2:
                            cleaned_content = match2.group(1).strip()
                        
                        # Pattern: 37 Title URL (without punctuation)
                        duplicate_pattern3 = f'^{ref_num}\\s+(.*)'
                        match3 = re.match(duplicate_pattern3, cleaned_content)
                        if match3:
                            cleaned_content = match3.group(1).strip()
                        
                        # Now process the cleaned content for URLs and formatting
                        url_match = re.search(r'https?://\S+', cleaned_content)
                        if url_match:
                            url = url_match.group(0)
                            before_url = cleaned_content[:url_match.start()].strip()
                            after_url = cleaned_content[url_match.end():].strip()
                            
                            # Add any text before the URL (title, description, etc.)
                            if before_url:
                                p.add_run(before_url + " ")
                            
                            # Add the URL as a hyperlink
                            add_hyperlink(p, url, url, '0000FF', True)
                            
                            # Add any text after the URL
                            if after_url:
                                p.add_run(" " + after_url)
                        else:
                            # No URL found, just add the cleaned content
                            p.add_run(cleaned_content)
                else:
                    # Other format, just add as is
                    p.add_run(f"[{i+1}]: ")
                    
                    # Try to extract a URL if present
                    url_match = re.search(r'https?://\S+', source)
                    if url_match:
                        url = url_match.group(0)
                        before_url = source[:url_match.start()]
                        if before_url:
                            p.add_run(before_url)
                        add_hyperlink(p, url, url, '0000FF', True)
                        after_url = source[url_match.end():].strip()
                        if after_url:
                            p.add_run(" " + after_url)
                    else:
                        # No URL found, just add the text
                        p.add_run(source)
            
            # Add space after sources
            doc.add_paragraph()
    
    # Save the document
    doc.save(output_path)
    return output_path

def add_hyperlink(paragraph, text, url, color="0000FF", underline=True):
    """
    Add a hyperlink to a paragraph.
    
    :param paragraph: The paragraph to add the hyperlink to
    :param text: The text to display
    :param url: The URL to link to
    :param color: The color of the link (in hex, default is blue)
    :param underline: Whether to underline the link (default is True)
    """
    # This gets access to the document.xml.rels file and gets a new relation id value
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    
    # Create the w:hyperlink tag and add needed values
    hyperlink = docx.oxml.shared.OxmlElement('w:hyperlink')
    hyperlink.set(docx.oxml.shared.qn('r:id'), r_id)
    
    # Create a new run object (a wrapper over a run element)
    new_run = docx.oxml.shared.OxmlElement('w:r')
    
    # Create a new run properties object
    rPr = docx.oxml.shared.OxmlElement('w:rPr')
    
    # Add color if provided
    if color:
        c = docx.oxml.shared.OxmlElement('w:color')
        c.set(docx.oxml.shared.qn('w:val'), color)
        rPr.append(c)
    
    # Add underline if specified
    if underline:
        u = docx.oxml.shared.OxmlElement('w:u')
        u.set(docx.oxml.shared.qn('w:val'), 'single')
        rPr.append(u)
    
    # Join all the xml elements together
    new_run.append(rPr)
    new_run.text = text
    hyperlink.append(new_run)
    
    # Add the hyperlink to the paragraph
    paragraph._p.append(hyperlink)
    
    return hyperlink

# Helper function to debug events
def debug_event(event, prefix=""):
    """Debug helper to print event structure"""
    logger.debug(f"{prefix}Event type: {type(event)}")
    if isinstance(event, dict):
        logger.debug(f"{prefix}Event keys: {list(event.keys())}")
        for key in event.keys():
            if isinstance(event[key], dict):
                logger.debug(f"{prefix}  {key} keys: {list(event[key].keys())}")
    logger.debug(f"{prefix}Event content: {event}")
    logger.debug(f"{prefix}---")

def load_topic_by_prefix(file_prefix: str, company_name: str):
    """Load topic template based on file prefix and format with company name."""
    try:
        # Try to find report_templates.json in common locations
        template_paths = [
            "report_templates.json",
            "../report_templates.json", 
            "../../report_templates.json",
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "report_templates.json")
        ]
        
        templates = None
        for template_path in template_paths:
            try:
                if os.path.exists(template_path):
                    with open(template_path, "r") as f:
                        templates = json.load(f)
                    break
            except Exception:
                # nosec B112 - legitimate use for finding config files in multiple paths
                continue
        
        if not templates:
            logger.warning("report_templates.json not found, using fallback templates")
            templates = {
                "OUTCOMES": """Conduct comprehensive Elite Sales Strategy research on {company_name} and produce a DETAILED, THOROUGH REPORT (minimum 8,000 words) with comprehensive analysis of: 1) Current Information Technology challenges, modernization needs, and infrastructure gaps with detailed assessment, 2) Overall business context including market position, financial health, and strategic direction with comprehensive analysis, 3) Key external challenges such as competitive pressures, regulatory changes, economic factors, and industry disruptions with detailed impact analysis, 4) Internal pain points including operational inefficiencies, technology debt, security vulnerabilities, and resource constraints with comprehensive evaluation, 5) Desired IT business outcomes and transformation goals including digital modernization, cloud strategy, cybersecurity improvements, operational efficiency gains, and technology investments with detailed roadmap analysis. Research their technology leadership, IT budget priorities, recent technology initiatives, vendor relationships, and any stated technology roadmap or digital transformation plans with comprehensive coverage. Provide detailed subsections, specific examples, data points, and evidence for all claims. Ensure each major section contains at least 800-1000 words of detailed analysis with actionable insights and specific recommendations.""",
                "NEWS": """Focus on {company_name} and produce a COMPREHENSIVE NEWS ANALYSIS REPORT (minimum 5,000 words) analyzing all recent news, press releases, company announcements, and significant business developments. Provide detailed coverage of: major corporate changes with impact analysis, financial updates with trend analysis, product launches with market implications, strategic partnerships with competitive advantages, mergers and acquisitions with integration analysis, leadership changes with organizational impact, and market developments affecting {company_name} with future predictions. Include specific dates, detailed context, source citations, and comprehensive analysis of implications for each news item.""",
                "COMPETITOR": """Focus on {company_name} and conduct a COMPREHENSIVE COMPETITIVE ANALYSIS REPORT (minimum 6,000 words) with detailed examination of their market position, key competitors with individual profiles, competitive advantages and disadvantages with specific examples, market share information with trend analysis, pricing strategies with detailed comparison, product differentiation with feature analysis, and recent competitive moves with impact assessment. Include comprehensive analysis of how {company_name} compares to industry leaders and emerging competitors, with detailed SWOT analysis, competitive positioning maps, and strategic recommendations for competitive advantage."""
            }
        
        # Get the template for the specified prefix
        if file_prefix in templates:
            template = templates[file_prefix]
            # Format the template with the company name
            return template.format(company_name=company_name)
        else:
            # Fallback to OUTCOMES template if prefix not found
            logger.warning(f"Template for prefix '{file_prefix}' not found. Using OUTCOMES template.")
            if "OUTCOMES" in templates:
                return templates["OUTCOMES"].format(company_name=company_name)
            else:
                # Ultimate fallback - create a basic topic aligned with Elite Sales Strategies
                return f"Conduct comprehensive Elite Sales Strategy research on {company_name} focusing on their Information Technology challenges, business context, external challenges, internal pain points, and desired IT business outcomes. Research their technology modernization needs, digital transformation goals, and technology investment priorities."
    
    except Exception as e:
        logger.error(f"Error loading topic template: {str(e)}")
        # Fallback to a basic topic if template loading fails
        return f"Conduct comprehensive Elite Sales Strategy research on {company_name} focusing on their Information Technology challenges, business context, external challenges, internal pain points, and desired IT business outcomes. Research their technology modernization needs, digital transformation goals, and technology investment priorities."

def extract_company_name(url: str, customer_name: str = None):
    """Extract a clean company name from URL or customer name."""
    if customer_name:
        # Use customer name if provided
        return customer_name
    
    # Extract from URL
    try:
        parsed_url = urlparse(url)
        domain = parsed_url.netloc
        
        # Remove www. prefix if present
        if domain.startswith('www.'):
            domain = domain[4:]
        
        # Get the first part of the domain (before the first dot)
        company = domain.split('.')[0]
        
        # Clean up and capitalize
        company = company.replace('-', ' ').replace('_', ' ')
        company = ' '.join(word.capitalize() for word in company.split())
        
        return company
    except:
        # Fallback to a simple extraction
        clean_url = url.replace('http://', '').replace('https://', '').replace('www.', '')
        return clean_url.split('.')[0].capitalize()

async def process_url(url, topic=None, customer_name=None, customer_metadata=None, 
                planner_model="gpt-4.1", planner_provider="azure_openai", 
                file_prefix=None, report_title_prefix=None):
    """Process a single URL to generate a research report"""
    try:
        # Extract company name for use in error messages
        company_name = extract_company_name(url, customer_name)
        logger.info(f"🔍 Researching {customer_name or url}")
        
        # If no topic is provided, create a default one aligned with Elite Sales Strategies
        if not topic:
            topic = f"""Conduct comprehensive Elite Sales Strategy research on {company_name} and produce a DETAILED, THOROUGH REPORT (minimum 8,000 words) focusing on:

**SECTION 1: EXECUTIVE SUMMARY & COMPANY OVERVIEW**
- Comprehensive company background, market position, and strategic direction
- Detailed financial health analysis and growth trajectory
- Key business metrics, performance indicators, and market share

**SECTION 2: CURRENT INFORMATION TECHNOLOGY LANDSCAPE**
- In-depth analysis of current IT infrastructure, systems, and technology stack
- Detailed assessment of modernization needs and infrastructure gaps
- Comprehensive review of existing technology investments and capabilities
- Analysis of current IT governance, policies, and management practices

**SECTION 3: BUSINESS CONTEXT & STRATEGIC DIRECTION**
- Detailed market position analysis with competitive landscape mapping
- Comprehensive financial health assessment with trend analysis
- Strategic direction evaluation with growth plans and market expansion
- Industry positioning and differentiation factors

**SECTION 4: EXTERNAL CHALLENGES & MARKET PRESSURES**
- Comprehensive competitive pressures analysis with key competitor profiles
- Detailed regulatory changes impact and compliance requirements
- Economic factors assessment and market disruption analysis
- Industry trends evaluation and future market predictions

**SECTION 5: INTERNAL PAIN POINTS & OPERATIONAL CHALLENGES**
- Detailed operational inefficiencies identification and impact analysis
- Comprehensive technology debt assessment and remediation needs
- Security vulnerabilities analysis with risk assessment
- Resource constraints evaluation and capacity planning needs

**SECTION 6: IT BUSINESS OUTCOMES & TRANSFORMATION GOALS**
- Comprehensive digital modernization strategy and roadmap
- Detailed cloud strategy analysis and migration planning
- Cybersecurity improvements framework and implementation plan
- Operational efficiency gains opportunities and ROI analysis
- Technology investments priorities and budget allocation

**SECTION 7: TECHNOLOGY LEADERSHIP & GOVERNANCE**
- Detailed analysis of technology leadership team and decision-making structure
- IT budget priorities assessment and spending patterns
- Recent technology initiatives evaluation and success metrics
- Vendor relationships analysis and partnership strategies

**SECTION 8: DIGITAL TRANSFORMATION ROADMAP**
- Comprehensive technology roadmap analysis and future planning
- Digital transformation initiatives and implementation timeline
- Innovation strategies and emerging technology adoption
- Change management and organizational readiness assessment

**RESEARCH METHODOLOGY:**
START YOUR RESEARCH BY THOROUGHLY ANALYZING THEIR WEBSITE AT {url} to understand their business model, services, solutions, and publicly stated technology initiatives. Use this as your primary foundation and then expand to additional sources as needed for comprehensive analysis.

**REPORT REQUIREMENTS:**
- Provide specific examples, data points, and evidence for all claims
- Include detailed subsections with comprehensive analysis
- Use bullet points, numbered lists, and structured formatting
- Cite specific sources and provide detailed context
- Ensure each major section contains at least 800-1000 words of detailed analysis
- Focus exclusively on {company_name} - do not research other companies
- Provide actionable insights and specific recommendations in each section"""
        

        
        # Collect the final report content
        report_content = ""
        
        # First try with recent data from 2024-2025 (365 days = ~mid-2024 to present)
        tavily_days_back = 365
        max_retries = 3  # Maximum number of retries for API failures
        
        # Run the research with enhanced retry mechanism for network/VPN issues
        retry_count = 0
        while retry_count < max_retries:
            try:
                logger.info(f"🔬 Starting research attempt {retry_count + 1}/{max_retries} for: {customer_name}")
                
                # Add heartbeat tracking to detect hangs
                last_activity = time.time()
                event_count = 0
                
                # Run the research with timeout protection
                async for event in research_topic(
                            topic=topic,  # Use the provided company-specific topic
                            urls=[url],
                            tavily_days_back=tavily_days_back,  # Look back 60 days initially
                            max_search_depth=3,    # Set to 3 for balanced research depth
                            planner_model=planner_model,
                            planner_provider=planner_provider,
                            writer_provider="azure_openai",
                            writer_model="gpt-4.1"
                ):
                    event_count += 1
                    last_activity = time.time()
                    
                    # Log progress every 5 events to monitor for hangs
                    if event_count % 5 == 0:
                        logger.info(f"📊 Research progress: {event_count} events processed, last activity: {time.strftime('%H:%M:%S')}")
                    # Debug the event
                    debug_event(event, prefix="  ")
                    
                    # Check if this is the final report event
                    if isinstance(event, dict) and "compile_final_report" in event:
                        # Extract the final report content
                        if "final_report" in event.get("compile_final_report", {}):
                            report_content = event["compile_final_report"]["final_report"]
                            logger.info(f"Final report content extracted, length: {len(report_content)}")
                        elif "report" in event:
                            # Alternative location for the report
                            report_content = event["report"]
                            logger.info(f"Report content found in event['report'], length: {len(report_content)}")
                        else:
                            # Try to find any content that might be the report
                            for key, value in event.items():
                                if isinstance(value, str) and len(value) > 100:
                                    logger.info(f"Potential report content found in key: {key}, length: {len(value)}")
                                    if not report_content:  # Only use if we haven't found anything else
                                        report_content = value
            
                # If we got here without an exception, break out of the retry loop
                break
                    
            except Exception as api_error:
                retry_count += 1
                error_str = str(api_error).lower()
                
                # Enhanced error detection for network/VPN issues
                is_network_error = any(term in error_str for term in [
                    '502 bad gateway', '503 service unavailable', '504 gateway timeout',
                    'connection', 'timeout', 'network', 'vpn', 'ssl', 'certificate',
                    'read timeout', 'connect timeout', 'connection reset', 'connection refused',
                    'name resolution failed', 'temporary failure', 'connection error'
                ])
                
                if is_network_error and retry_count < max_retries:
                    wait_time = min(15 * (2 ** (retry_count - 1)), 120)  # Exponential backoff: 15s, 30s, 60s, max 120s
                    logger.warning(f"🌐 Network/VPN error detected: {str(api_error)[:200]}")
                    logger.info(f"🔄 Retrying in {wait_time} seconds... (Attempt {retry_count}/{max_retries})")
                    logger.info("💡 This is likely a VPN disconnection or network interruption - will retry automatically")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"❌ Research failed after {retry_count} attempts: {str(api_error)[:200]}")
                    if retry_count >= max_retries:
                        logger.error("🚨 Max retries exceeded - this company will be skipped (can be resumed later)")
                    # If it's not a network error or we've exhausted retries, re-raise the exception
                    raise
        
        # If no content was found, try again with a longer lookback period (still keeping to 2024-2025)
        if not report_content:
            logger.warning(f"No content found with {tavily_days_back} days lookback. Trying with 450 days (early 2024)...")
            tavily_days_back = 450
            
            # Reset retry counter for the second attempt
            retry_count = 0
            while retry_count < max_retries:
                try:
                    # Run the research again with longer lookback
                    async for event in research_topic(
                        topic=topic,  # Use the provided company-specific topic
                        urls=[url],
                        tavily_days_back=tavily_days_back,  # Look back to early 2024
                        max_search_depth=3,    # Set to 3 for balanced research depth
                        planner_model=planner_model,
                        planner_provider=planner_provider,
                        writer_provider="azure_openai",
                        writer_model="gpt-4.1"
                    ):
                        # Debug the event
                        debug_event(event, prefix="  ")
                        
                        # Check if this is the final report event
                        if isinstance(event, dict) and "compile_final_report" in event:
                            # Extract the final report content
                            if "final_report" in event.get("compile_final_report", {}):
                                report_content = event["compile_final_report"]["final_report"]
                                logger.info(f"Final report content extracted with {tavily_days_back} days lookback, length: {len(report_content)}")
                            elif "report" in event:
                                # Alternative location for the report
                                report_content = event["report"]
                                logger.info(f"Report content found in event['report'] with {tavily_days_back} days lookback, length: {len(report_content)}")
                    
                    # If we got here without an exception, break out of the retry loop
                    break
                    
                except Exception as api_error:
                    retry_count += 1
                    if "502 Bad Gateway" in str(api_error) and retry_count < max_retries:
                        wait_time = 10 * retry_count  # Exponential backoff: 10s, 20s, 30s
                        logger.warning(f"Tavily API error with extended lookback: {str(api_error)}. Retrying in {wait_time} seconds... (Attempt {retry_count}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    else:
                        # If it's not a 502 error or we've exhausted retries, re-raise the exception
                        logger.error(f"Failed to process URL {url} after {retry_count} retries: {str(api_error)}")
                        raise

    except Exception as e:
        logger.error(f"❌ Error researching {customer_name or url}: {str(e)}")
        error_type = type(e).__name__
        error_details = str(e)
        
        if "502 Bad Gateway" in error_details:
            error_type = "TavilyAPIError"
            logger.error("Tavily API temporary outage - retry later")
        elif "429" in error_details or "Too Many Requests" in error_details:
            error_type = "RateLimitError"
            logger.error("Rate limiting issue - reduce request frequency")
        
        # Save progress with error information
        save_progress(url, False, error_type)
        return None

    # If we have report content, save it
    if report_content and len(report_content) > 200:
        file_paths = save_markdown_report(
            url=url,
            content=report_content,
            topic=topic or f"Research on {company_name}",
            customer_name=customer_name,
            customer_metadata=customer_metadata,
            file_prefix=file_prefix,
            report_title_prefix=report_title_prefix
        )
        
        # Always return success if we have research content, regardless of GCS upload status
        logger.info("✅ Research completed for %s", customer_name or url)
        
        if file_paths and isinstance(file_paths, dict):
            # GCS upload successful
            if 'markdown_gcs_url' in file_paths:
                logger.info("   Markdown report saved to: %s", file_paths['markdown_gcs_url'])
            if 'docx_gcs_url' in file_paths:
                logger.info("   Word document saved to: %s", file_paths['docx_gcs_url'])
            if 'json_gcs_url' in file_paths:
                logger.info("   JSON report saved to: %s", file_paths['json_gcs_url'])
        else:
            # GCS upload failed, but research content was generated
            logger.warning(f"GCS upload failed for {customer_name or url}, but research content was generated")
            
        # Save progress for successful processing
        save_progress(url, True)
        
        # Return success=True if we have research content, regardless of GCS upload
        return {
            'file_paths': file_paths,
            'research_content': report_content,
            'company_name': company_name,
            'success': True  # Success based on research generation, not GCS upload
        }
    
    # If content is too short, log warning and save progress
    logger.warning(f"No substantial research content found for {customer_name or url}")
    save_progress(url, False, "InsufficientContent")
    return None

async def process_data(url=None, customer_df=None, topic=None, customer_name=None, customer_metadata=None, 
                       file_prefix=None, report_title_prefix=None, planner_model="gpt-4.1", planner_provider="azure_openai"):
    """
    Process data from a URL or DataFrame to generate research reports.
    
    This function can process either a single URL or a DataFrame containing multiple URLs.
    
    Args:
        url (str, optional): A single URL to process.
        customer_df (DataFrame, optional): DataFrame with customer data including URLs.
        topic (str, optional): Research topic to focus on. If not provided, a default will be generated based on file_prefix.
        customer_name (str, optional): Name of the customer for a single URL.
        customer_metadata (dict, optional): Additional metadata for a single URL.
        file_prefix (str, optional): Custom prefix for output filenames. Must be one of: NEWS, COMPETITOR, OUTCOMES.
        report_title_prefix (str, optional): Custom prefix for report titles.
        planner_model (str): Model name for the planner.
        planner_provider (str): Provider name for the planner.
        
    Returns:
        For a single URL: Tuple of (result_dict, success_flag)
        For a DataFrame: List of Tuples (url, result_dict, success_flag)
    """
    # Validate and standardize the file prefix
    if not file_prefix:
        # Default to OUTCOMES if not specified
        file_prefix = "OUTCOMES"
    else:
        file_prefix = file_prefix.upper()
        # Restrict to one of the three allowed prefixes
        if file_prefix not in ["NEWS", "COMPETITOR", "OUTCOMES"]:
            logger.warning(f"Invalid file_prefix '{file_prefix}'. Must be one of: NEWS, COMPETITOR, OUTCOMES. Defaulting to OUTCOMES.")
            file_prefix = "OUTCOMES"
    
    # Process a single URL
    if url:
        try:
            # Extract company name for use in loading topic
            company_name_for_topic = extract_company_name(url, customer_name)
            
            # If no topic is provided, load it based on the file prefix
            if not topic:
                topic = load_topic_by_prefix(file_prefix, company_name_for_topic)
                logger.info(f"Using {file_prefix} template for topic generation")
            
            # Set report title prefix based on file prefix if not explicitly provided
            if not report_title_prefix:
                if file_prefix == "NEWS":
                    report_title_prefix = "News"
                elif file_prefix == "COMPETITOR":
                    report_title_prefix = "Competitive Analysis"
                else:  # OUTCOMES
                    report_title_prefix = "Outcomes Analysis"
            
            # Process the URL
            result = await process_url(
                url=url,
                topic=topic,
                customer_name=customer_name,
                customer_metadata=customer_metadata,
                planner_model=planner_model,
                planner_provider=planner_provider,
                file_prefix=file_prefix,
                report_title_prefix=report_title_prefix
            )
            
            # Determine success based on whether we got a result
            success = result is not None
            
            return result, success
        except Exception as e:
            logger.error(f"Error processing URL {url}: {str(e)}")
            return None, False
    
    # Process a DataFrame with multiple URLs
    elif customer_df is not None:
        results = []
        
        # Check if the necessary columns exist
        if 'WEBSITE' not in customer_df.columns:
            logger.error("DataFrame must contain a 'WEBSITE' column")
            return []
        
        # Process each URL in the DataFrame
        for index, row in customer_df.iterrows():
            url = row['WEBSITE']
            if not url or not isinstance(url, str):
                logger.warning(f"Skipping invalid URL at index {index}: {url}")
                results.append((url, None, False))
                continue
            
            # Extract customer name if available
            customer_name = row.get('SAVM_NAME_WITH_ID', None)
            
            # Create metadata dictionary from all available columns
            metadata = {}
            for column in customer_df.columns:
                if column != 'WEBSITE' and pd.notna(row[column]):
                    if isinstance(row[column], (int, float, str, bool)):
                        metadata[column] = row[column]
                    else:
                        metadata[column] = str(row[column])
            
            try:
                # Extract company name for use in loading topic
                company_name_for_topic = extract_company_name(url, customer_name)
                
                # If no topic is provided, load it based on the file prefix
                current_topic = topic
                if not current_topic:
                    current_topic = load_topic_by_prefix(file_prefix, company_name_for_topic)
                    logger.info(f"Using {file_prefix} template for topic generation")
                
                # Set report title prefix based on file prefix if not explicitly provided
                current_report_title_prefix = report_title_prefix
                if not current_report_title_prefix:
                    if file_prefix == "NEWS":
                        current_report_title_prefix = "News"
                    elif file_prefix == "COMPETITOR":
                        current_report_title_prefix = "Competitive Analysis"
                    else:  # OUTCOMES
                        current_report_title_prefix = "Outcomes Analysis"
                
                # Process the URL
                result = await process_url(
                    url=url,
                    topic=current_topic,
                    customer_name=customer_name,
                    customer_metadata=metadata,
                    planner_model=planner_model,
                    planner_provider=planner_provider,
                    file_prefix=file_prefix,
                    report_title_prefix=current_report_title_prefix
                )
                
                # Determine success based on whether we got a result
                success = result is not None
                
                results.append((url, result, success))
                
                # Add a small delay to avoid overwhelming the APIs
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.error(f"Error processing URL {url}: {str(e)}")
                results.append((url, None, False))
        
        return results
    
    else:
        logger.error("Either url or customer_df must be provided")
        return None, False

async def main():
    """Main entry point for the research agent - currently not used in main workflow."""
    # customer_data = load_customer_data()  # Function not implemented
    customer_data = []
    
    if not customer_data:
        logger.warning("No valid customers found. Exiting.")
        return
    
    logger.info(f"Starting research on {len(customer_data)} customers:")
    for url, customer_name, _, _ in customer_data[:10]:
        logger.info(f"- {customer_name or 'Unknown'}: {url}")
    
    if len(customer_data) > 10:
        logger.info(f"... and {len(customer_data) - 10} more")
    
    async def process_all_urls():
        """Process all URLs in the customer data list"""
        # Load progress to see where we left off
        progress = load_progress()
        last_processed_url = progress.get('last_processed_url') if progress else None
        
        # Flag to track if we should start processing (False if we need to skip to last processed URL)
        should_process = not last_processed_url
        
        for url, customer_name, customer_metadata, topic in customer_data:
            # If we have a last processed URL and haven't reached it yet, skip
            if last_processed_url and not should_process:
                if url == last_processed_url:
                    # We found the last processed URL, start processing from next one
                    should_process = True
                continue
            
            try:
                logger.info(f"\nProcessing {url} for {customer_name}")
                result = await process_url(
                    url=url,
                    topic=topic,
                    customer_name=customer_name,
                    customer_metadata=customer_metadata
                )
                
                if result:
                    logger.info(f"✅ Successfully processed {url}")
                else:
                    logger.error(f"❌ Failed to process {url}")
                
            except Exception as e:
                logger.error(f"Error processing {url}: {str(e)}")
                # Save progress with error
                save_progress(url, False, type(e).__name__)
        
        logger.info("\nAll research tasks completed!")
    
    await process_all_urls()

# Progress tracking for batch processing
PROGRESS_FILE = "research_progress.json"

def save_progress(url: str, success: bool, error_type: str = None):
    """Save progress to track the last processed URL and any errors"""
    try:
        progress_data = {
            "last_processed_url": url,
            "timestamp": datetime.now().isoformat(),
            "success": success
        }
        if error_type:
            progress_data["error_type"] = error_type
            
        with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
            json.dump(progress_data, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to save progress: {str(e)}")

def load_progress() -> dict:
    """Load progress from the progress file"""
    try:
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load progress: {str(e)}")
    return None

class ResearchAgent:
    """
    Research Agent wrapper class for LangGraph workflow integration.
    
    Provides a unified interface for conducting company research using the
    deep research capabilities from the open_deep_research library.
    """
    
    def __init__(self):
        """Initialize the Research Agent."""
        self.logger = logging.getLogger(__name__)
        self.logger.info("ResearchAgent initialized")
    
    async def research_company(self, company_name: str, website: str = "", additional_context: dict = None) -> str:
        """
        Research a company and return the research results.
        
        Args:
            company_name: Name of the company to research
            website: Company website URL (optional)
            additional_context: Additional context about the company (optional)
            
        Returns:
            Research results as a string
        """
        try:
            self.logger.info(f"Starting research for company: {company_name}")
            
            # Create a research topic based on the company name and context
            topic = f"Focus specifically on {company_name}, analyzing recent news about the company's operations, strategic initiatives, and IT priorities with emphasis on their specific IT challenges, pain points, and desired outcomes."
            
            # Add additional context if available
            if additional_context:
                industry = additional_context.get('industry', '')
                location = additional_context.get('location', '')
                revenue = additional_context.get('revenue', '')
                
                if industry:
                    topic += f" The company is in the {industry} industry."
                if location:
                    topic += f" The company is located in {location}."
                if revenue:
                    topic += f" The company has annual revenue of approximately ${revenue}K."
            
            # Determine URLs to research
            urls = []
            if website and website.strip():
                urls = [website.strip()]
            
            # Use the process_url function if we have a website, otherwise use research_topic
            if urls:
                self.logger.info(f"Researching with URL: {urls[0]}")
                process_result = await process_url(
                    url=urls[0],
                    topic=topic,
                    customer_name=company_name
                )
                
                # Extract research content from the new return format
                if isinstance(process_result, dict) and 'research_content' in process_result:
                    research_result = process_result['research_content']
                else:
                    research_result = f"Research completed for {company_name} but content format unexpected."
            else:
                self.logger.info("Researching without specific URL using topic-based research")
                # Collect research results from the research_topic function
                research_content = ""
                final_report = ""
                
                async for event in research_topic(
                    topic=topic,
                    urls=urls if urls else None,
                    tavily_days_back=365,
                    max_search_depth=3
                ):
                    # Extract content from the event stream
                    if isinstance(event, dict):
                        # Look for the final report in the event
                        for _, value in event.items():  # key not used, only need value
                            if isinstance(value, dict):
                                # Check for final report
                                if 'final_report' in value:
                                    final_report = str(value['final_report'])
                                    self.logger.info(f"Found final report, length: {len(final_report)}")
                                elif 'report' in value:
                                    research_content += str(value['report']) + "\n"
                                elif 'content' in value:
                                    research_content += str(value['content']) + "\n"
                            elif 'content' in str(value).lower():
                                research_content += str(value) + "\n"
                
                # Use final_report if available, otherwise use accumulated content
                if final_report:
                    research_result = final_report
                elif research_content.strip():
                    research_result = research_content.strip()
                else:
                    research_result = f"Research completed for {company_name} using topic-based analysis."
            
            self.logger.info(f"Research completed for {company_name}")
            return research_result
            
        except Exception as e:
            self.logger.error(f"Research failed for {company_name}: {str(e)}")
            return f"Research failed for {company_name}: {str(e)}"

# Make the ResearchAgent class available for import
__all__ = ['ResearchAgent', 'research_topic', 'process_url']

if __name__ == "__main__":
    logger.info("Starting research process...")
    
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Error in main execution: {str(e)}")
