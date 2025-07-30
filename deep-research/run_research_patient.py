#!/usr/bin/env python3
"""
Patient auto-restart wrapper for deep research workflow.
Allows MUCH longer processing time before restarting (60 minutes instead of 10).
This prevents interrupting CSV write operations.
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


class PatientResearchAutoRestart:
    def __init__(self):
        self.logger = setup_deep_research_logging('patient_restart')
        self.process = None
        self.max_hang_time = 3600  # 60 MINUTES without progress (not 10!)
        self.restart_count = 0
        self.max_restarts = 10  # Fewer restarts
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
            
            # Count companies with actual research content (not just CSV rows)
            completed_research = df[
                df['research_report'].notna() & 
                (df['research_report'].str.len() > 100)
            ]
            current_company_count = len(completed_research)
            
            if current_company_count > self.last_company_count:
                # Progress made!
                self.last_company_count = current_company_count
                self.last_progress_time = time.time()
                total_companies = len(df)
                remaining = total_companies - current_company_count
                progress_pct = (current_company_count / total_companies) * 100
                
                self.logger.info(f"✅ Progress: {current_company_count:,}/{total_companies:,} companies researched ({progress_pct:.1f}%) - {remaining:,} remaining")
                return True
            else:
                # Check if we've been stuck too long
                time_since_progress = time.time() - self.last_progress_time
                if time_since_progress > self.max_hang_time:
                    self.logger.warning(f"⚠️ No progress for {time_since_progress/60:.1f} minutes - process may be hung")
                    return False
                else:
                    minutes_since = time_since_progress / 60
                    self.logger.info(f"⏳ Waiting for progress... {minutes_since:.1f} minutes since last update (max: {self.max_hang_time/60:.0f} min)")
                    return True
                    
        except Exception as e:
            self.logger.warning(f"⚠️ Error checking progress: {str(e)}")
            return True  # Assume it's okay if we can't check
            
    def start_research_process(self):
        """Start the research process."""
        try:
            self.logger.info(f"🚀 Starting patient research process (restart #{self.restart_count})")
            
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
                
                # Wait longer for graceful shutdown (research might be saving)
                try:
                    self.process.wait(timeout=120)  # 2 minutes to save progress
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
        """Main monitoring loop with patient auto-restart."""
        self.logger.info("🐌 Starting PATIENT auto-restart monitoring for deep research workflow")
        self.logger.info(f"📊 Will restart only if no progress for {self.max_hang_time/60:.0f} minutes")
        self.logger.info(f"🔄 Maximum restarts: {self.max_restarts}")
        self.logger.info("⚠️ This gives research plenty of time to complete and save results!")
        
        while self.restart_count < self.max_restarts:
            try:
                # Start the process if it's not running
                if not self.is_process_running():
                    if self.restart_count > 0:
                        self.logger.warning(f"🔄 Process ended - restarting (#{self.restart_count})")
                        
                    if not self.start_research_process():
                        self.logger.error("❌ Failed to start process - waiting 60 seconds before retry")
                        await asyncio.sleep(60)
                        self.restart_count += 1
                        continue
                        
                    self.restart_count += 1
                    
                # Monitor for progress every 10 minutes (much more patient)
                await asyncio.sleep(600)  # 10 minutes between checks
                
                if not self.check_progress():
                    self.logger.warning("🚨 Process appears to be truly hung after 60 minutes - restarting...")
                    self.stop_research_process()
                    await asyncio.sleep(30)  # Longer pause before restart
                    
            except KeyboardInterrupt:
                self.logger.info("⚠️ Received interrupt signal - shutting down...")
                self.stop_research_process()
                break
                
            except Exception as e:
                self.logger.error(f"❌ Error in monitoring loop: {str(e)}")
                await asyncio.sleep(60)  # Wait before continuing
                
        if self.restart_count >= self.max_restarts:
            self.logger.error(f"🚨 Maximum restart limit reached ({self.max_restarts})")
            
        self.stop_research_process()
        self.logger.info("🏁 Patient auto-restart monitoring ended")


async def main():
    """Main entry point."""
    monitor = PatientResearchAutoRestart()
    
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