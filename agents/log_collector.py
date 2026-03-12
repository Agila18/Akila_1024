"""
agents/log_collector.py
Centralized logger that captures agent activity and steps.
"""
import os
import json
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "agent_activity.jsonl")

def log_step(agent_name, step, status, details=None):
    """Log an agent step to file and print to terminal."""
    entry = {
        "timestamp": datetime.now().isoformat(),
        "agent": agent_name,
        "step": step,
        "status": status,
        "details": details or {}
    }
    
    # Print to terminal
    print(f"[{entry['timestamp']}] {agent_name} | {step} | {status}")
    if details:
        print(f"  -> {str(details)[:200]}...")
        
    # Append to JSONL
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"Error writing to log file: {e}")

def get_logs():
    """Read all logs from the JSONL file."""
    logs = []
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    logs.append(json.loads(line))
    except Exception as e:
        print(f"Error reading logs: {e}")
    return logs

def clear_logs():
    """Clear all agent logs."""
    try:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("")
        return True
    except Exception as e:
        print(f"Error clearing logs: {e}")
        return False
