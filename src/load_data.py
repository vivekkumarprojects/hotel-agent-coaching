"""Step 1: list the hotel calls, and which speaker is the agent in each one."""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config


def build_manifest(root, domain):
    calls = defaultdict(dict)
    for f in sorted(Path(root).glob("test/*/metadata.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            m = re.match(r"(.+)_channel([12])[.]wav$", Path(r["file_name"]).name)
            if r["domain"].lower() != domain or not m:
                continue
            c = calls[m.group(1)]
            c["call_id"], c["accent"] = m.group(1), r["accent"]
            c[r["role"] + "_audio"] = f"test/{f.parent.name}/{r['file_name']}"
            if r["role"] == "agent":
                c["agent_channel"], c["speaker_id"] = int(m.group(2)), str(r["speaker_id"])
    full = [c for _, c in sorted(calls.items()) if "agent_audio" in c and "customer_audio" in c]
    names = {}
    for c in full:
        c["agent"] = names.setdefault(c["speaker_id"], f"Agent {len(names) + 1:02d}")
    return full


if __name__ == "__main__":
    from huggingface_hub import snapshot_download
    root = snapshot_download(config.DATASET, repo_type="dataset", allow_patterns=["test/*/metadata.jsonl"])
    calls = build_manifest(root, config.DOMAIN)[:config.N_CALLS]
    config.MANIFEST.write_text(json.dumps(calls, indent=1), encoding="utf-8")
    print(f"{len(calls)} calls by {len({c['agent'] for c in calls})} agents")
