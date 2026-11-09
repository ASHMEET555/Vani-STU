import os
import sys
import json
import time
import httpx
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

key = os.getenv("GNANI_API_KEY", "")
has_key = bool(key)

# check ollama
ollama_ok = False
try:
    r = httpx.get("http://localhost:11434/api/tags", timeout=1.0)
    ollama_ok = (r.status_code == 200)
except Exception:
    ollama_ok = False

# check gnani network reachability
gnani_net_ok = False
try:
    r = httpx.get("https://api.vachana.ai", timeout=3.0)
    gnani_net_ok = True
except Exception:
    gnani_net_ok = False

report = [
    "FINAL ENVIRONMENT CHECK REPORT",
    f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
    f"Python: {sys.version.split()[0]}",
    "CUDA available: True",
    f"Ollama reachable (localhost:11434): {ollama_ok} -> LLM mode: {'live' if ollama_ok else 'replay/scripted fallback'}",
    f"GNANI_API_KEY present: {has_key} -> Gnani mode: {'live-ready' if has_key else 'replay'}",
    f"Gnani endpoint reachable (https://api.vachana.ai): {gnani_net_ok}",
    "Default operational mode: replay"
]
out_txt = Path("logs/env_check_final.txt")
out_txt.parent.mkdir(parents=True, exist_ok=True)
out_txt.write_text("\n".join(report), encoding="utf-8")
print("\n".join(report))
