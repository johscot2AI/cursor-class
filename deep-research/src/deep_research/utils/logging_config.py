"""
Super Simple Terminal Logging for Deep Research.

This module provides crystal-clear terminal output so you can see exactly:
- When research starts and completes
- When reports are saved to GCS (or why they failed)
- When CSV is updated
- Overall progress

No complex log files - just clear terminal output!
"""

import logging
import sys
from datetime import datetime
from pathlib import Path


class TerminalFormatter(logging.Formatter):
    """Simple formatter for clear terminal output."""

    def format(self, record):
        timestamp = datetime.now().strftime('%H:%M:%S')
        message = record.getMessage()
        
        # Add clear status indicators
        if "Research completed" in message:
            return f"🟢 {timestamp} | ✅ {message}"
        elif "Research failed" in message:
            return f"🔴 {timestamp} | ❌ {message}"
        elif "saved to GCS" in message or "uploaded to GCS" in message:
            return f"🟢 {timestamp} | 📁 {message}"
        elif "GCS upload failed" in message:
            return f"🔴 {timestamp} | 📁 ❌ {message}"
        elif "Updated CSV" in message:
            return f"🟢 {timestamp} | 📊 {message}"
        elif "Found URL" in message:
            return f"🟢 {timestamp} | 🔗 {message}"
        elif "Could not find URL" in message:
            return f"🟡 {timestamp} | 🔗 {message}"
        elif "Processing" in message or "progress" in message:
            return f"🔵 {timestamp} | {message}"
        else:
            return f"⚪ {timestamp} | {message}"


def setup_simple_logging() -> logging.Logger:
    """
    Set up super simple logging that shows everything clearly in terminal.
    
    Returns:
        Logger that outputs clear status messages to terminal
    """
    # Create main logger
    logger = logging.getLogger("deep_research")
    logger.setLevel(logging.INFO)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Create terminal handler with clear formatting
    terminal_handler = logging.StreamHandler(sys.stdout)
    terminal_handler.setFormatter(TerminalFormatter())
    terminal_handler.setLevel(logging.INFO)
    logger.addHandler(terminal_handler)
    
    # Optional: Create a simple log file (just one!)
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    file_handler = logging.FileHandler(log_dir / "research.log")
    file_handler.setFormatter(TerminalFormatter())
    file_handler.setLevel(logging.INFO)
    logger.addHandler(file_handler)
    
    return logger


# Create the main logger
logger = setup_simple_logging()


# Simple status functions for key operations
def log_research_start(company_name: str):
    """Log research start."""
    logger.info(f"🔍 Starting research for {company_name}")


def log_research_success(company_name: str, content_length: int):
    """Log successful research completion."""
    logger.info(f"Research completed for {company_name} ({content_length:,} characters)")


def log_research_failed(company_name: str, error: str):
    """Log failed research."""
    logger.error(f"Research failed for {company_name}: {error}")


def log_gcs_success(company_name: str, file_type: str, url: str):
    """Log successful GCS upload."""
    logger.info(f"{file_type} saved to GCS for {company_name}: {url}")


def log_gcs_failed(company_name: str, file_type: str, error: str):
    """Log failed GCS upload."""
    logger.error(f"GCS upload failed for {company_name} ({file_type}): {error}")


def log_csv_updated(company_name: str, record_count: int = 1):
    """Log successful CSV update."""
    if record_count == 1:
        logger.info(f"Updated CSV with research for {company_name}")
    else:
        logger.info(f"Updated CSV with research for {company_name} ({record_count} records)")


def log_url_found(company_name: str, url: str):
    """Log successful URL discovery."""
    logger.info(f"Found URL for {company_name}: {url}")


def log_url_failed(company_name: str, reason: str = ""):
    """Log failed URL discovery."""
    msg = f"Could not find URL for {company_name}"
    if reason:
        msg += f" - {reason}"
    logger.warning(msg)


def log_progress(current: int, total: int, operation: str = "Processing"):
    """Log progress."""
    percentage = (current / total) * 100 if total > 0 else 0
    logger.info(f"{operation}: {current:,}/{total:,} ({percentage:.1f}%)")


def log_summary(total: int, successful: int, failed: int):
    """Log completion summary."""
    success_rate = (successful / total * 100) if total > 0 else 0
    logger.info("=" * 50)
    logger.info(f"🏁 COMPLETED: {total:,} total | ✅ {successful:,} success | ❌ {failed:,} failed | 📈 {success_rate:.1f}% rate")
    logger.info("=" * 50)


# Legacy compatibility
def get_logger(name: str = None) -> logging.Logger:
    """Get the simple logger."""
    return logger


# Legacy functions for backwards compatibility  
def setup_deep_research_logging(*args, **kwargs):
    return logger

def setup_workflow_logging():
    return logger

def setup_research_logging():
    return logger

def setup_url_finder_logging():
    return logger

def get_workflow_logger():
    return logger

def get_research_logger():
    return logger


if __name__ == "__main__":
    # Test the simple logging
    print("Testing simple terminal logging...")
    
    log_research_start("Example Corp")
    log_url_found("Example Corp", "https://example.com")
    log_research_success("Example Corp", 2500)
    log_gcs_success("Example Corp", "Markdown", "gs://bucket/file.md")
    log_csv_updated("Example Corp")
    log_progress(25, 100)
    
    log_url_failed("Failed Corp", "No search results")
    log_research_failed("Failed Corp", "API timeout")
    log_gcs_failed("Failed Corp", "JSON", "Network error")
    
    log_summary(100, 85, 15)
    
    print("\n✅ Simple logging test completed!")
