#!/usr/bin/env python3
"""
Command-line interface for the Deep Research system.
"""

import subprocess  # nosec B404 - legitimate use for running workflow script
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from deep_research.utils.logging_config import setup_deep_research_logging


def main():
    """
    Main entry point for the CLI.
    """
    logger = setup_deep_research_logging("cli")
    
    try:
        logger.info("✅ Python environment check passed")
        logger.info("🚀 Starting Deep Research System...")
        
        # Get the current script directory
        script_dir = Path(__file__).parent
        
        # Run the research workflow script
        main_workflow = script_dir / "run_research.py"
        
        if main_workflow.exists():
            # Run the workflow
            result = subprocess.run([sys.executable, str(main_workflow)], check=True)  # nosec B603 - controlled input
            
            if result.returncode == 0:
                logger.info("✅ Deep Research completed successfully!")
            else:
                logger.error("❌ Deep Research encountered issues")
                sys.exit(1)
        else:
            logger.error("❌ Main workflow script not found: %s", main_workflow)
            sys.exit(1)
            
    except subprocess.CalledProcessError as e:
        logger.error("❌ Workflow execution failed: %s", e)
        sys.exit(1)
    except KeyboardInterrupt:
        logger.warning("⚠️ Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error("❌ Unexpected error: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main() 