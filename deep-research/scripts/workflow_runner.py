#!/usr/bin/env python3
"""
Workflow runner for processing multiple companies through the Deep Research pipeline.
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

# Add the project to Python path for env_config
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "deep_research" / "utils"))
import env_config

# Import logging configuration
try:
    from logging_config import get_workflow_logger
except ImportError:
    # Fallback logging
    import logging

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

    def get_workflow_logger():
        return logging.getLogger(__name__)


# Set up logger
logger = get_workflow_logger()


class WorkflowRunner:
    """Main workflow runner for processing companies."""

    def __init__(self):
        self.logger = logger
        self.output_dir = Path("outputs")
        self.output_dir.mkdir(exist_ok=True)

        # Initialize API keys
        self.openai_key = env_config.get_openai_api_key()
        self.tavily_key = env_config.get_tavily_api_key()

        # Log configuration status
        self.logger.info("WorkflowRunner initialized")
        self.logger.info(f"OpenAI API: {'✅ Available' if self.openai_key else '❌ Missing'}")
        self.logger.info(f"Tavily API: {'✅ Available' if self.tavily_key else '❌ Missing'}")

    def get_csv_files(self, directory: Path) -> List[Path]:
        """Get all CSV files from a directory."""
        csv_files = list(directory.glob("*.csv"))
        self.logger.info(f"Found {len(csv_files)} CSV files in {directory}")
        return csv_files

    def process_dry_run(self, csv_files: List[Path]):
        """Process dry run - show what would be done without actually doing it."""
        self.logger.info("=" * 60)
        self.logger.info("DRY RUN - Nothing will be processed")
        self.logger.info("=" * 60)

        self.logger.info(f"CSV Files to process: {len(csv_files)}")
        for file_path in csv_files:
            self.logger.info(f"  - {file_path}")

        self.logger.info(f"Output directory: {self.output_dir}")
        self.logger.info(
            f"Google Cloud Storage: {'Enabled' if env_config.get_gcs_bucket_name() else 'Disabled'}"
        )
        self.logger.info(f"Tavily API: {'Configured' if self.tavily_key else 'Not configured'}")
        self.logger.info(f"OpenAI API: {'Configured' if self.openai_key else 'Not configured'}")

        self.logger.info("Workflow would:")
        self.logger.info("  1. Process CSV files and merge account data")
        self.logger.info("  2. Use existing research where available")
        self.logger.info("  3. Find missing company URLs using AI")
        self.logger.info("  4. Conduct research for companies without existing research")
        self.logger.info("  5. Generate Markdown, JSON, and Word reports")
        self.logger.info("  6. Save results to CSV file in outputs folder")
        self.logger.info("  7. Upload reports to Google Cloud Storage (if enabled)")
        self.logger.info("=" * 60)

    async def process_workflow(self, csv_files: List[Path]) -> Dict[str, Any]:
        """Process the complete workflow."""
        self.logger.info("Starting workflow processing")

        start_time = datetime.now()

        # Initialize state
        state = {
            "batch_id": f"batch_{start_time.strftime('%Y%m%d_%H%M%S')}",
            "start_time": start_time,
            "csv_files": csv_files,
            "progress": {
                "total_files": len(csv_files),
                "processed_files": 0,
                "total_accounts": 0,
                "successful_research": 0,
                "failed_research": 0,
                "url_finds": 0,
                "url_failures": 0,
            },
        }

        self.logger.info(f"Batch ID: {state['batch_id']}")
        self.logger.info(f"Processing {len(csv_files)} CSV files")

        # Process each CSV file
        for csv_file in csv_files:
            self.logger.info(f"Processing file: {csv_file}")

            try:
                # Load CSV data
                df = pd.read_csv(csv_file)
                self.logger.info(f"Loaded {len(df)} rows from {csv_file}")

                state["progress"]["total_accounts"] += len(df)

                # Process each company in the file
                for index, row in df.iterrows():
                    company_name = row.get("company_name", row.get("Company Name", ""))
                    if not company_name:
                        self.logger.warning(f"Row {index}: No company name found")
                        continue

                    self.logger.debug(f"Processing company: {company_name}")

                    # Simulate processing (replace with actual workflow)
                    await asyncio.sleep(0.1)  # Simulate work

                    # Update progress
                    state["progress"]["successful_research"] += 1

                state["progress"]["processed_files"] += 1

            except Exception as e:
                self.logger.error(f"Error processing {csv_file}: {str(e)}")
                state["progress"]["failed_research"] += 1

        # Calculate final statistics
        end_time = datetime.now()
        duration = end_time - start_time

        state["end_time"] = end_time
        state["duration"] = duration.total_seconds()

        self.logger.info("=" * 60)
        self.logger.info("WORKFLOW COMPLETED")
        self.logger.info("=" * 60)
        self.logger.info(f"Batch ID: {state['batch_id']}")
        self.logger.info(f"Total Accounts: {state['progress']['total_accounts']}")
        self.logger.info(f"Successful Research: {state['progress']['successful_research']}")
        self.logger.info(f"Failed Research: {state['progress']['failed_research']}")
        self.logger.info(f"Processing Time: {duration}")
        self.logger.info("=" * 60)

        return state


async def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Deep Research Workflow Runner")
    parser.add_argument(
        "--input-dir", type=str, default="inputs", help="Directory containing CSV files to process"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Show what would be done without actually processing"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    if args.verbose:
        logger.setLevel("DEBUG")

    # Initialize workflow runner
    runner = WorkflowRunner()

    # Get input directory
    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        logger.error(f"Input directory does not exist: {input_dir}")
        sys.exit(1)

    # Get CSV files
    csv_files = runner.get_csv_files(input_dir)

    if not csv_files:
        logger.error(f"No CSV files found in {input_dir}")
        sys.exit(1)

    # Process
    if args.dry_run:
        runner.process_dry_run(csv_files)
    else:
        final_state = await runner.process_workflow(csv_files)
        logger.info(f"Final state: {final_state}")


if __name__ == "__main__":
    asyncio.run(main())
