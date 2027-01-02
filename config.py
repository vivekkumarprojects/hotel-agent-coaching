"""All settings in one place. Values come from .env, or the defaults below."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

N_CALLS = int(os.getenv("N_CALLS", "54"))
DOMAIN = os.getenv("DOMAIN", "hospitality")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small.en")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.1:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

DATASET = "apptek-com/apptek_callcenter_dialogues"
PROMPT_VERSION = "agent-v5"

DATA = ROOT / "data"
WORK = DATA / "work"                 # step outputs, not uploaded to GitHub
MANIFEST = WORK / "calls.json"
TRANSCRIPTS = WORK / "transcripts"
TRANSCRIPT_FILE = DATA / "transcripts.jsonl"   # all transcripts, so scoring can be rerun without Whisper
SCORES = WORK / "scores"
DB = DATA / "results.db"
CSV = DATA / "agent_scores.csv"
CORRECTIONS = DATA / "corrections.csv"
SKILLS = ROOT / "prompts" / "skills.json"
SYSTEM_PROMPT = ROOT / "prompts" / "agent_scoring.txt"
REASON_PROMPT = ROOT / "prompts" / "call_reason.txt"
OUTCOME_PROMPT = ROOT / "prompts" / "call_outcome.txt"
CANCEL_PROMPT = ROOT / "prompts" / "cancel_outcome.txt"

for folder in (TRANSCRIPTS, SCORES):
    folder.mkdir(parents=True, exist_ok=True)
