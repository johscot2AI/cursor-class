#!/usr/bin/env python3
"""
Real-time Tavily API Call Monitor
Shows live Tavily API activity with stats and call details.
"""

import re
import time
import subprocess
from datetime import datetime, timedelta
from collections import defaultdict, deque

class TavilyMonitor:
    def __init__(self):
        self.call_history = deque(maxlen=1000)  # Keep last 1000 calls
        self.calls_per_minute = defaultdict(int)
        self.total_calls = 0
        
    def parse_log_line(self, line):
        """Parse a log line and extract Tavily call info."""
        # Look for Tavily API calls
        tavily_match = re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}).*HTTP Request: POST https://api\.tavily\.com/search.*"HTTP/1\.1 (\d{3}) (\w+)"', line)
        
        if tavily_match:
            timestamp_str = tavily_match.group(1)
            status_code = tavily_match.group(2)
            status_text = tavily_match.group(3)
            
            try:
                # Parse timestamp
                timestamp = datetime.strptime(timestamp_str.split(',')[0], '%Y-%m-%d %H:%M:%S')
                
                return {
                    'timestamp': timestamp,
                    'status_code': status_code,
                    'status_text': status_text,
                    'success': status_code == '200'
                }
            except:
                pass
        
        return None
    
    def update_stats(self, call_info):
        """Update call statistics."""
        self.total_calls += 1
        self.call_history.append(call_info)
        
        # Track calls per minute
        minute_key = call_info['timestamp'].strftime('%Y-%m-%d %H:%M')
        self.calls_per_minute[minute_key] += 1
    
    def get_recent_stats(self, minutes=10):
        """Get statistics for recent calls."""
        now = datetime.now()
        recent_cutoff = now - timedelta(minutes=minutes)
        
        recent_calls = [call for call in self.call_history if call['timestamp'] > recent_cutoff]
        successful_calls = [call for call in recent_calls if call['success']]
        
        return {
            'total_recent': len(recent_calls),
            'successful_recent': len(successful_calls),
            'success_rate': len(successful_calls) / len(recent_calls) * 100 if recent_calls else 0,
            'calls_per_minute': len(recent_calls) / minutes if recent_calls else 0
        }
    
    def print_stats(self):
        """Print current statistics."""
        print(f"\n🔥 TAVILY API MONITOR - {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 60)
        
        # Overall stats
        print(f"📊 Total Tavily calls: {self.total_calls}")
        
        if self.call_history:
            last_call = self.call_history[-1]
            print(f"⏰ Last call: {last_call['timestamp'].strftime('%H:%M:%S')} - {last_call['status_code']} {last_call['status_text']}")
        
        # Recent activity (last 10 minutes)
        recent_stats = self.get_recent_stats(10)
        print(f"📈 Last 10 min: {recent_stats['total_recent']} calls ({recent_stats['success_rate']:.1f}% success)")
        print(f"⚡ Rate: {recent_stats['calls_per_minute']:.1f} calls/minute")
        
        # Show recent calls
        print(f"\n🕐 Recent Tavily Calls:")
        for call in list(self.call_history)[-5:]:
            status_emoji = "✅" if call['success'] else "❌"
            print(f"   {status_emoji} {call['timestamp'].strftime('%H:%M:%S')} - {call['status_code']} {call['status_text']}")
    
    def monitor_live(self):
        """Start live monitoring of Tavily API calls."""
        print("🔥 Starting Real-Time Tavily API Monitor...")
        print("📡 Watching logs/research.log for Tavily API calls")
        print("⌨️  Press Ctrl+C to stop\n")
        
        try:
            # Start tailing the log file
            process = subprocess.Popen(
                ['tail', '-f', 'logs/research.log'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                bufsize=1
            )
            
            last_stats_time = time.time()
            
            for line in process.stdout:
                call_info = self.parse_log_line(line.strip())
                
                if call_info:
                    self.update_stats(call_info)
                    
                    # Print the call in real-time
                    status_emoji = "✅" if call_info['success'] else "❌"
                    print(f"{status_emoji} {call_info['timestamp'].strftime('%H:%M:%S')} - Tavily API call - {call_info['status_code']} {call_info['status_text']}")
                
                # Print stats every 30 seconds
                if time.time() - last_stats_time > 30:
                    self.print_stats()
                    last_stats_time = time.time()
                    
        except KeyboardInterrupt:
            print("\n⏹️  Stopping monitor...")
            process.terminate()
        except Exception as e:
            print(f"❌ Error monitoring logs: {e}")

def main():
    monitor = TavilyMonitor()
    
    # First, scan existing log file for historical data
    print("📖 Loading historical Tavily API calls...")
    
    try:
        with open('logs/research.log', 'r') as f:
            for line in f:
                call_info = monitor.parse_log_line(line.strip())
                if call_info:
                    monitor.update_stats(call_info)
        
        print(f"✅ Loaded {monitor.total_calls} historical Tavily calls")
        monitor.print_stats()
        
    except FileNotFoundError:
        print("⚠️ logs/research.log not found - starting fresh")
    
    # Start live monitoring
    monitor.monitor_live()

if __name__ == "__main__":
    main() 