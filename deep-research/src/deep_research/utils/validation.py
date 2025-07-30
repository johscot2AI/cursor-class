"""
Validation utilities for Deep Research.

This module provides common validation functions for URLs, emails, filenames,
and other data types used throughout the application.
"""

import os
import re
from pathlib import Path
from typing import List, Optional, Union
from urllib.parse import urlparse, urlunparse

from ..utils.logging_config import get_logger

logger = get_logger(__name__)


def validate_url(url: str, require_scheme: bool = True) -> bool:
    """
    Validate if a string is a valid URL.

    Args:
        url: URL string to validate
        require_scheme: Whether to require http/https scheme

    Returns:
        bool: True if valid URL, False otherwise
    """
    if not url or not isinstance(url, str):
        return False

    try:
        result = urlparse(url.strip())

        # Check if scheme is present when required
        if require_scheme and not result.scheme:
            return False

        # Check if netloc (domain) is present
        if not result.netloc:
            return False

        # Check for valid scheme if present
        if result.scheme and result.scheme not in ["http", "https"]:
            return False

        return True

    except Exception as e:
        logger.debug(f"URL validation failed for '{url}': {e}")
        return False


def validate_email(email: str) -> bool:
    """
    Validate if a string is a valid email address.

    Args:
        email: Email string to validate

    Returns:
        bool: True if valid email, False otherwise
    """
    if not email or not isinstance(email, str):
        return False

    # Basic email regex pattern
    email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"

    try:
        email = email.strip()
        return bool(re.match(email_pattern, email))
    except Exception as e:
        logger.debug(f"Email validation failed for '{email}': {e}")
        return False


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """
    Sanitize a filename by removing invalid characters and truncating length.

    Args:
        filename: Original filename
        max_length: Maximum filename length

    Returns:
        str: Sanitized filename
    """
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
        name, ext = os.path.splitext(sanitized)
        available_length = max_length - len(ext)
        sanitized = name[:available_length] + ext

    # Ensure filename is not empty
    if not sanitized:
        return "untitled"

    return sanitized


def validate_file_path(file_path: Union[str, Path]) -> bool:
    """
    Validate if a file path exists and is accessible.

    Args:
        file_path: Path to validate

    Returns:
        bool: True if valid and accessible, False otherwise
    """
    try:
        path = Path(file_path)
        return path.exists() and path.is_file()
    except Exception as e:
        logger.debug(f"File path validation failed for '{file_path}': {e}")
        return False


def validate_directory_path(dir_path: Union[str, Path]) -> bool:
    """
    Validate if a directory path exists and is accessible.

    Args:
        dir_path: Directory path to validate

    Returns:
        bool: True if valid and accessible, False otherwise
    """
    try:
        path = Path(dir_path)
        return path.exists() and path.is_dir()
    except Exception as e:
        logger.debug(f"Directory path validation failed for '{dir_path}': {e}")
        return False


def validate_api_key(api_key: str, min_length: int = 10) -> bool:
    """
    Validate if an API key appears to be valid.

    Args:
        api_key: API key to validate
        min_length: Minimum expected length

    Returns:
        bool: True if appears valid, False otherwise
    """
    if not api_key or not isinstance(api_key, str):
        return False

    # Basic validation - non-empty, minimum length, no whitespace
    api_key = api_key.strip()

    if len(api_key) < min_length:
        return False

    if " " in api_key:
        return False

    return True


def validate_company_name(company_name: str) -> bool:
    """
    Validate if a company name appears to be valid.

    Args:
        company_name: Company name to validate

    Returns:
        bool: True if appears valid, False otherwise
    """
    if not company_name or not isinstance(company_name, str):
        return False

    # Basic validation - non-empty, reasonable length
    company_name = company_name.strip()

    if len(company_name) < 2:
        return False

    if len(company_name) > 200:
        return False

    # Check for obviously invalid patterns
    if company_name.lower() in ["test", "example", "null", "undefined", "none"]:
        return False

    return True


def validate_search_query(query: str) -> bool:
    """
    Validate if a search query is valid.

    Args:
        query: Search query to validate

    Returns:
        bool: True if valid, False otherwise
    """
    if not query or not isinstance(query, str):
        return False

    query = query.strip()

    # Basic validation - non-empty, reasonable length
    if len(query) < 3:
        return False

    if len(query) > 1000:
        return False

    return True


def validate_date_string(date_str: str, format_str: str = "%Y-%m-%d") -> bool:
    """
    Validate if a string represents a valid date.

    Args:
        date_str: Date string to validate
        format_str: Expected date format

    Returns:
        bool: True if valid date, False otherwise
    """
    if not date_str or not isinstance(date_str, str):
        return False

    try:
        from datetime import datetime

        datetime.strptime(date_str, format_str)
        return True
    except ValueError:
        return False


def normalize_url(url: str) -> Optional[str]:
    """
    Normalize a URL by adding scheme if missing and cleaning up.

    Args:
        url: URL to normalize

    Returns:
        Optional[str]: Normalized URL or None if invalid
    """
    if not url or not isinstance(url, str):
        return None

    url = url.strip()

    # Add scheme if missing
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        # Parse and reconstruct to normalize
        parsed = urlparse(url)

        # Validate the result
        if not parsed.netloc:
            return None

        # Reconstruct with normalized components
        normalized = urlunparse(
            (
                parsed.scheme,
                parsed.netloc.lower(),
                parsed.path,
                parsed.params,
                parsed.query,
                parsed.fragment,
            )
        )

        return normalized

    except Exception as e:
        logger.debug(f"URL normalization failed for '{url}': {e}")
        return None


def validate_config_value(value: str, value_type: str) -> bool:
    """
    Validate configuration values based on their expected type.

    Args:
        value: Value to validate
        value_type: Expected type ('string', 'int', 'float', 'bool', 'url', 'email')

    Returns:
        bool: True if valid, False otherwise
    """
    if not isinstance(value, str):
        return False

    value = value.strip()

    if value_type == "string":
        return len(value) > 0

    elif value_type == "int":
        try:
            int(value)
            return True
        except ValueError:
            return False

    elif value_type == "float":
        try:
            float(value)
            return True
        except ValueError:
            return False

    elif value_type == "bool":
        return value.lower() in ["true", "false", "1", "0", "yes", "no", "on", "off"]

    elif value_type == "url":
        return validate_url(value)

    elif value_type == "email":
        return validate_email(value)

    else:
        logger.warning(f"Unknown validation type: {value_type}")
        return False


def validate_json_structure(data: dict, required_keys: List[str]) -> bool:
    """
    Validate if a dictionary has all required keys.

    Args:
        data: Dictionary to validate
        required_keys: List of required keys

    Returns:
        bool: True if all required keys present, False otherwise
    """
    if not isinstance(data, dict):
        return False

    for key in required_keys:
        if key not in data:
            logger.debug(f"Missing required key: {key}")
            return False

    return True


def validate_port_number(port: Union[str, int]) -> bool:
    """
    Validate if a port number is valid.

    Args:
        port: Port number to validate

    Returns:
        bool: True if valid port, False otherwise
    """
    try:
        port_int = int(port)
        return 1 <= port_int <= 65535
    except (ValueError, TypeError):
        return False
