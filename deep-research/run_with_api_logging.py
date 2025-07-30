#!/usr/bin/env python3
"""
Run research with enhanced API-level logging to monitor Tavily calls.
"""

import asyncio
import sys
import logging
import os
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

def setup_api_logging():
    """Set up logging to capture HTTP requests."""
    
    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)
    
    # Set up comprehensive logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('logs/api_detailed.log')
        ]
    )
    
    # Enable specific loggers for API monitoring
    logging.getLogger("httpx").setLevel(logging.INFO)
    logging.getLogger("openai").setLevel(logging.INFO) 
    logging.getLogger("tavily").setLevel(logging.INFO)
    logging.getLogger("deep_research").setLevel(logging.INFO)
    
    print("🔥 API-level logging enabled!")
    print("📡 HTTP requests will be logged to:")
    print("   • Console output")
    print("   • logs/api_detailed.log")
    print("=" * 50)
    
    return logging.getLogger("api_research")

async def main():
    """Main entry point with API logging."""
    logger = setup_api_logging()
    
    logger.info("🚀 Starting Research with API Call Monitoring")
    logger.info("📊 All Tavily and OpenAI calls will be visible")
    
    # Import here to avoid circular imports
    from research_workflow import ResearchWorkflow
    
    workflow = ResearchWorkflow()
    
    # Run the research workflow
    logger.info("Starting research workflow...")
    success = await workflow.run_research_workflow()
    
    if success:
        logger.info("✅ Workflow completed successfully!")
        return 0
    else:
        logger.error("❌ Workflow failed!")
        return 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n⚠️ Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        sys.exit(1) 