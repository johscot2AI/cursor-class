#!/usr/bin/env python3
"""
Enhanced logging script that shows detailed API calls.
"""

import asyncio
import sys
import logging
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

def setup_enhanced_logging():
    """Set up enhanced logging to show API calls."""
    
    # Set up root logger
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('logs/api_calls.log')
        ]
    )
    
    # Enable httpx logging to see HTTP requests
    logging.getLogger("httpx").setLevel(logging.INFO)
    
    # Enable other relevant loggers
    logging.getLogger("openai").setLevel(logging.INFO)
    logging.getLogger("tavily").setLevel(logging.INFO)
    logging.getLogger("deep_research").setLevel(logging.INFO)
    
    return logging.getLogger("enhanced_research")

async def main():
    """Main entry point with enhanced logging."""
    logger = setup_enhanced_logging()
    
    logger.info("🔬 Enhanced Deep Research Workflow with API Logging")
    logger.info("=" * 60)
    logger.info("📡 You will see detailed HTTP requests to:")
    logger.info("   • OpenAI Azure API")  
    logger.info("   • Tavily Search API")
    logger.info("=" * 60)
    
    # Import here to avoid circular imports
    from research_workflow import ResearchWorkflow
    
    workflow = ResearchWorkflow()
    
    # Run the integrated research workflow
    logger.info("Running research workflow with API call logging...")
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
        logger = logging.getLogger("enhanced_research")
        logger.warning("⚠️ Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger = logging.getLogger("enhanced_research")
        logger.error("❌ Unexpected error in main workflow: %s", e)
        sys.exit(1) 