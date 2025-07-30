#!/usr/bin/env python3
"""
Auto-restart wrapper for deep research workflow.
Monitors for hangs/crashes and automatically restarts the process.
Handles VPN disconnections and network interruptions gracefully.
"""

import asyncio
import subprocess
import sys
import time
import signal
import os
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd

# Add project paths
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from deep_research.utils.logging_config import setup_deep_research_logging


class ResearchAutoRestart:
    def __init__(self):
        self.logger = setup_deep_research_logging('auto_restart')
        self.process = None
        self.max_hang_time = 600  # 10 minutes without progress = hung (companies take 3-5 min each)
        self.restart_count = 0
        self.max_restarts = 50  # Maximum number of restarts before giving up
        self.output_file = None
        self.last_progress_time = time.time()
        self.last_company_count = 0
        
    def find_latest_output_file(self):
        """Find the most recent output file to monitor progress."""
        outputs_dir = Path("outputs")
        if not outputs_dir.exists():
            return None
            
        csv_files = list(outputs_dir.glob("research_results_all_400k_plus_customers_*.csv"))
        if not csv_files:
            return None
            
        # Get the most recent file
        latest_file = max(csv_files, key=lambda f: f.stat().st_mtime)
        self.logger.info(f"📊 Monitoring progress in: {latest_file.name}")
        return latest_file
        
    def check_progress(self):
        """Check if progress is being made in the research."""
        if not self.output_file or not self.output_file.exists():
            self.output_file = self.find_latest_output_file()
            if not self.output_file:
                return True  # No file yet, assume it's starting up
                
        try:
            df = pd.read_csv(self.output_file)
            current_company_count = df[df['research_report'].notna()]['CSAV_UNIQUE_NAME'].nunique()
            
            if current_company_count > self.last_company_count:
                # Progress made!
                self.last_company_count = current_company_count
                self.last_progress_time = time.time()
                total_companies = 11909
                remaining = total_companies - current_company_count
                progress_pct = (current_company_count / total_companies) * 100
                
                self.logger.info(f"✅ Progress: {current_company_count:,}/{total_companies:,} companies ({progress_pct:.1f}%) - {remaining:,} remaining")
                return True
            else:
                # Check if we've been stuck too long
                time_since_progress = time.time() - self.last_progress_time
                if time_since_progress > self.max_hang_time:
                    self.logger.warning(f"⚠️ No progress for {time_since_progress/60:.1f} minutes - process may be hung")
                    return False
                else:
                    return True
                    
        except Exception as e:
            self.logger.warning(f"⚠️ Error checking progress: {str(e)}")
            return True  # Assume it's okay if we can't check
            
    def start_research_process(self):
        """Start the research process."""
        try:
            self.logger.info(f"🚀 Starting research process (restart #{self.restart_count})")
            
            # Use the virtual environment if it exists
            venv_python = Path("venv/bin/python")
            python_cmd = str(venv_python) if venv_python.exists() else "python"
            
            cmd = [python_cmd, "run_research.py"]
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )
            
            self.logger.info(f"✅ Research process started with PID: {self.process.pid}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to start research process: {str(e)}")
            return False
            
    def stop_research_process(self):
        """Stop the current research process."""
        if self.process:
            try:
                self.logger.info("🛑 Stopping research process...")
                self.process.terminate()
                
                # Wait a bit for graceful shutdown
                try:
                    self.process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    self.logger.warning("⚡ Process didn't stop gracefully, force killing...")
                    self.process.kill()
                    self.process.wait()
                    
                self.logger.info("✅ Research process stopped")
                
            except Exception as e:
                self.logger.error(f"❌ Error stopping process: {str(e)}")
                
            finally:
                self.process = None
                
    def is_process_running(self):
        """Check if the research process is still running."""
        if not self.process:
            return False
            
        poll_result = self.process.poll()
        return poll_result is None
        
    async def monitor_and_restart(self):
        """Main monitoring loop with auto-restart."""
        self.logger.info("🔍 Starting auto-restart monitoring for deep research workflow")
        self.logger.info(f"📊 Will restart if no progress for {self.max_hang_time/60:.0f} minutes (companies take 3-5 min each)")
        self.logger.info(f"🔄 Maximum restarts: {self.max_restarts}")
        
        while self.restart_count < self.max_restarts:
            try:
                # Start the process if it's not running
                if not self.is_process_running():
                    if self.restart_count > 0:
                        self.logger.warning(f"🔄 Process crashed or stopped - restarting (#{self.restart_count})")
                        
                    if not self.start_research_process():
                        self.logger.error("❌ Failed to start process - waiting 60 seconds before retry")
                        await asyncio.sleep(60)
                        self.restart_count += 1
                        continue
                        
                    self.restart_count += 1
                    
                # Monitor for progress every 5 minutes (allowing time for research completion)
                await asyncio.sleep(300)
                
                if not self.check_progress():
                    self.logger.warning("🚨 Process appears to be hung - restarting...")
                    self.stop_research_process()
                    await asyncio.sleep(10)  # Brief pause before restart
                    
            except KeyboardInterrupt:
                self.logger.info("⚠️ Received interrupt signal - shutting down...")
                self.stop_research_process()
                break
                
            except Exception as e:
                self.logger.error(f"❌ Error in monitoring loop: {str(e)}")
                await asyncio.sleep(60)  # Wait before continuing
                
        if self.restart_count >= self.max_restarts:
            self.logger.error(f"🚨 Maximum restart limit reached ({self.max_restarts})")
            self.logger.error("💡 Please check for persistent issues or increase max_restarts")
            
        self.stop_research_process()
        self.logger.info("🏁 Auto-restart monitoring ended")


async def main():
    """Main entry point."""
    monitor = ResearchAutoRestart()
    
    # Handle shutdown signals gracefully
    def signal_handler(signum, frame):
        monitor.logger.info(f"📡 Received signal {signum} - initiating graceful shutdown...")
        monitor.stop_research_process()
        sys.exit(0)
        
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    await monitor.monitor_and_restart()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⚠️ Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Fatal error: {str(e)}")
        sys.exit(1) 