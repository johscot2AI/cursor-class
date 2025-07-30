#!/usr/bin/env python3
"""
Main research workflow runner with integrated URL finding.
"""

import asyncio
import sys
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

from deep_research.utils.logging_config import setup_workflow_logging


async def main():
    """Main entry point for the research workflow."""
    logger = setup_workflow_logging()
    
    logger.info("🔬 Deep Research Workflow")
    logger.info("=" * 50)
    
    # Import here to avoid circular imports
    from research_workflow import ResearchWorkflow
    
    workflow = ResearchWorkflow()
    
    # Run the integrated research workflow (includes URL finding as needed)
    logger.info("Running research workflow with integrated URL finding...")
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
        logger = setup_workflow_logging()
        logger.warning("⚠️ Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger = setup_workflow_logging()
        logger.error("❌ Unexpected error in main workflow: %s", e)
        sys.exit(1)
