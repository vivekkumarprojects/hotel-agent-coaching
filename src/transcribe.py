"""Step 2: turn each call into text with Whisper. Finished calls are skipped."""
import ctypes
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config


def load_cuda12():
    """Colab ships newer CUDA files than faster-whisper expects, so load the CUDA 12 ones first."""
    waiting = sorted(glob.glob("/content/cuda12/nvidia/*/lib/*.so*"))
    for _ in range(4):
        left = []
        for lib in waiting:
            try:
                ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)
            except OSError:
                left.append(lib)
        waiting = left


def to_phrases(words, pause=0.7):
    """Join words into phrases, starting a new one after a pause."""
    phrases = []
    for start, end, text in words:
        if phrases and start - phrases[-1][1] < pause:
            phrases[-1] = (phrases[-1][0], end, phrases[-1][2] + text)
        else:
            phrases.append((start, end, text))
    return phrases


def merge_turns(agent, customer):
    """Put both speakers in time order and join neighbouring phrases by the same person."""
    parts = sorted([(s, e, "Agent", t) for s, e, t in agent] + [(s, e, "Customer", t) for s, e, t in customer])
    turns = []
    for s, e, who, t in parts:
        t = t.strip()
        if not t:
            continue
        if turns and turns[-1]["speaker"] == who:
            turns[-1]["text"] += " " + t
            turns[-1]["end"] = max(turns[-1]["end"], e)
        else:
            turns.append(dict(start=s, end=e, speaker=who, text=t))
    return turns


def is_done(path, call):
    if not path.exists():
        return False
    t = json.loads(path.read_text(encoding="utf-8"))
    return t["whisper_model"] == config.WHISPER_MODEL and t.get("agent_channel", 1) == call["agent_channel"]


def load_saved():
    """Reuse the transcripts that come with the project."""
    if config.TRANSCRIPT_FILE.exists():
        for line in config.TRANSCRIPT_FILE.read_text(encoding="utf-8").splitlines():
            path = config.TRANSCRIPTS / f"{json.loads(line)['call_id']}.json"
            if not path.exists():
                path.write_text(line, encoding="utf-8")


def save_all(calls):
    texts = [json.loads((config.TRANSCRIPTS / f"{c['call_id']}.json").read_text(encoding="utf-8")) for c in calls]
    config.TRANSCRIPT_FILE.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in texts), encoding="utf-8")


def main():
    load_saved()
    calls = json.loads(config.MANIFEST.read_text(encoding="utf-8"))
    todo = [c for c in calls if not is_done(config.TRANSCRIPTS / f"{c['call_id']}.json", c)]
    print(f"{len(calls) - len(todo)} already done, {len(todo)} to transcribe", flush=True)
    if not todo:
        return
    load_cuda12()
    import ctranslate2
    import librosa
    from faster_whisper import WhisperModel
    from huggingface_hub import hf_hub_download

    gpu = ctranslate2.get_cuda_device_count() > 0
    model = WhisperModel(config.WHISPER_MODEL, device="cuda" if gpu else "cpu", compute_type="float16" if gpu else "int8")

    def transcribe(repo_path):
        audio, _ = librosa.load(hf_hub_download(config.DATASET, repo_path, repo_type="dataset"), sr=16000, mono=True)
        segments, info = model.transcribe(audio, language="en", vad_filter=True, condition_on_previous_text=False,
                                          word_timestamps=True)
        return to_phrases((w.start, w.end, w.word) for s in segments for w in s.words), info.duration

    for i, c in enumerate(todo, 1):
        agent, d1 = transcribe(c["agent_audio"])
        customer, d2 = transcribe(c["customer_audio"])
        out = dict(call_id=c["call_id"], duration_s=round(max(d1, d2), 1), whisper_model=config.WHISPER_MODEL,
                   agent_channel=c["agent_channel"], turns=merge_turns(agent, customer))
        (config.TRANSCRIPTS / f"{c['call_id']}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"{i}/{len(todo)} {c['call_id']}", flush=True)
    save_all(calls)


if __name__ == "__main__":
    main()
