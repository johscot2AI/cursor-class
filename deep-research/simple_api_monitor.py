#!/usr/bin/env python3
"""
Simple API Monitor - Shows real-time API calls in clean terminal output
"""

import subprocess
import sys
import re
from datetime import datetime

def monitor_api_calls():
    """Monitor API calls and show them in clean terminal format."""
    
    print("🔥 SIMPLE API MONITOR")
    print("=" * 50)
    print("✅ Monitoring Tavily + OpenAI API calls")
    print("⚡ Press Ctrl+C to stop")
    print("-" * 50)
    
    try:
        # Use tail -f to follow the log file
        process = subprocess.Popen(
            ['tail', '-f', 'logs/api_calls.log'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True
        )
        
        tavily_count = 0
        openai_count = 0
        
        for line in process.stdout:
            line = line.strip()
            if not line:
                continue
                
            # Look for Tavily API calls
            if 'api.tavily.com/search' in line:
                tavily_count += 1
                timestamp = datetime.now().strftime("%H:%M:%S")
                status = "✅" if "200 OK" in line else "❌"
                print(f"🔍 {timestamp} | Tavily Search #{tavily_count} {status}")
                
            # Look for OpenAI API calls
            elif 'openai.azure.com' in line and 'chat/completions' in line:
                openai_count += 1
                timestamp = datetime.now().strftime("%H:%M:%S")
                status = "✅" if "200 OK" in line else "❌"
                print(f"🤖 {timestamp} | OpenAI Chat #{openai_count} {status}")
                
            # Show any errors
            elif 'ERROR' in line.upper():
                timestamp = datetime.now().strftime("%H:%M:%S")
                print(f"❌ {timestamp} | ERROR: {line}")
                
    except KeyboardInterrupt:
        print("\n👋 Stopping API monitor...")
        process.terminate()
    except FileNotFoundError:
        print("❌ Log file not found: logs/api_calls.log")
        print("💡 Make sure research is running with API logging enabled")

if __name__ == "__main__":
    monitor_api_calls() 