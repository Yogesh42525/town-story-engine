"""Make the narration for a video: <clip>/audio/vo_raw.(mp3|wav), from the clip's script.txt.

    python audio_tools/make_voice.py <clip_dir>                 use the voice picked in settings.json
    python audio_tools/make_voice.py <clip_dir> --provider elevenlabs
    python audio_tools/make_voice.py --list [provider]          show the voices you can pick

Two ways to make the voice (pick one in settings.json -> "voice" -> "provider"):

    chatterbox   FREE. Runs on your own computer, no account. Copies a short recording of the voice you
                 want (assets/verity_ref.wav). Downloads the model the first time.          (default)
    elevenlabs   The best voices. Needs an ElevenLabs key in keys.env (free plan: about 10 minutes a month).

If the picked one fails, the other one is tried next, so you always get a voice.

TTS_DRY_RUN=1 writes one second of silence instead of generating anything: a quick way to test the whole
pipeline with no GPU, no model download and no reference recording.
"""
import argparse
import os
import re
import sys
import urllib.request
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import settings  # noqa: E402

SR = 24000            # chatterbox's native sample rate
EXAGGERATION = 0.72   # how much the voice acts out the words
CFG_WEIGHT = 0.35     # how closely it follows the reference recording
GAP = 0.30            # silence between generated lines (a breath)

DEFAULT_VOICE = {"chatterbox": "", "elevenlabs": "TX3LPaxmHKxFdv7VOQHJ"}
SOME_VOICES = {
    "chatterbox": ["the voice is your own reference recording, so there is nothing to pick:",
                   "record 5-10 seconds of a clear voice and save it as assets/verity_ref.wav"],
    "elevenlabs": ["TX3LPaxmHKxFdv7VOQHJ (Liam, default)", "pNInz6obpgDQGcFmaJgB (Adam)",
                   "ErXwobaYiN019PkySvjV (Antoni)", "...or paste any voice id from elevenlabs.io/app/voice-library"],
}

_MODEL = None         # one Chatterbox instance, reused for every line and every clip


def ref_wav():
    """The recording chatterbox copies. A relative path is read from the engine folder."""
    p = settings.load()["voice"].get("ref_wav") or "assets/verity_ref.wav"
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def dry_run(path):
    """TTS_DRY_RUN=1: one second of silence at chatterbox's rate. No torch, no model, no reference file."""
    w = wave.open(path, "w")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(b"\x00\x00" * SR)
    w.close()
    return path


def chatterbox(text, voice, speed, out_dir):
    """Generate the narration one line at a time with a cached Chatterbox model."""
    path = os.path.join(out_dir, "vo_raw.wav")
    if os.environ.get("TTS_DRY_RUN") == "1":
        print("TTS_DRY_RUN=1: writing one second of silence instead of generating a voice")
        return dry_run(path)

    import torch
    import torchaudio
    from chatterbox.tts import ChatterboxTTS

    global _MODEL
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if _MODEL is None:
        print("loading the voice model on %s (the first run downloads it)..." % device)
        _MODEL = ChatterboxTTS.from_pretrained(device=device)

    ref = ref_wav()
    if not os.path.exists(ref):
        raise RuntimeError("no reference voice at %s - drop a 5-10 second recording of a clear voice there"
                           % ref)

    # One line at a time: generating the whole script in one go makes the model rush and add uneven
    # pauses. The model is loaded once above and reused between all of these calls.
    lines = [s.strip() for s in re.findall(r"[^.!?]+[.!?]+[\"')”]*|[^.!?]+$", text) if s.strip()] or [text]
    takes = []
    for line in lines:
        wav = _MODEL.generate(line, audio_prompt_path=ref,
                              exaggeration=EXAGGERATION, cfg_weight=CFG_WEIGHT)
        wav = torch.as_tensor(wav).float().cpu().reshape(-1)   # (1, T) or (T, 1) -> (T,)
        takes += [wav, torch.zeros(int(GAP * SR))]
    torchaudio.save(path, torch.cat(takes[:-1]).unsqueeze(0), SR)
    if os.path.getsize(path) < 2000:
        raise RuntimeError("chatterbox came back with an empty voice file")
    return path


def elevenlabs(text, voice, speed, out_dir):
    import json
    key = settings.key("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("no ELEVENLABS_API_KEY in keys.env")
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/text-to-speech/%s" % voice,
        data=json.dumps(dict(text=text, model_id="eleven_multilingual_v2",
                             voice_settings=dict(stability=0.45, similarity_boost=0.8,
                                                 speed=max(0.7, min(1.2, speed))))).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    path = os.path.join(out_dir, "vo_raw.mp3")
    try:
        data = urllib.request.urlopen(req, timeout=300).read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("ElevenLabs said no (HTTP %d): %s" % (e.code, e.read()[:300].decode("utf8", "replace")))
    open(path, "wb").write(data)
    return path


PROVIDERS = dict(chatterbox=chatterbox, elevenlabs=elevenlabs)


def make(clip, provider=None, voice=None, speed=None):
    cfg = settings.load()["voice"]
    provider = provider or cfg.get("provider") or "chatterbox"
    if provider not in PROVIDERS:
        print('your settings.json says provider "%s", which this engine no longer has; using chatterbox'
              % provider)
        provider = "chatterbox"
    speed = float(speed or cfg.get("speed", 1.1))
    text = open(os.path.join(clip, "script.txt"), encoding="utf8").read().strip()
    out_dir = os.path.join(clip, "audio")
    os.makedirs(out_dir, exist_ok=True)
    for old in ("vo_raw.mp3", "vo_raw.wav"):
        if os.path.exists(os.path.join(out_dir, old)):
            os.remove(os.path.join(out_dir, old))
    # the chosen one first, then whichever other one can actually run (ElevenLabs needs a key)
    order = [provider] + [p for p in PROVIDERS
                          if p != provider and (p != "elevenlabs" or settings.key("ELEVENLABS_API_KEY"))]
    for i, p in enumerate(order):
        v = (voice or cfg.get(p + "_voice")) if i == 0 else cfg.get(p + "_voice")
        v = (v or DEFAULT_VOICE[p]).split(" ")[0]
        try:
            path = PROVIDERS[p](text, v, speed, out_dir)
            print("voice made with %s%s -> %s" % (p, " (%s)" % v if v else "", path))
            return path
        except Exception as e:  # noqa: BLE001  (try the next one)
            print("the %s voice did not work: %s" % (p, e))
    sys.exit("No voice could be made. Check your internet and assets/verity_ref.wav, or record yourself "
             "and save it as " + os.path.join(out_dir, "vo_raw.mp3"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip", nargs="?")
    ap.add_argument("--provider", choices=list(PROVIDERS))
    ap.add_argument("--voice")
    ap.add_argument("--speed", type=float)
    ap.add_argument("--list", nargs="?", const="all")
    a = ap.parse_args()
    if a.list:
        for p, vs in SOME_VOICES.items():
            if a.list in ("all", p):
                print(p + ":")
                for v in vs:
                    print("   " + v)
        return
    if not a.clip:
        ap.error("give the clip folder, e.g. bounce/clips/my_video")
    make(a.clip, a.provider, a.voice, a.speed)


if __name__ == "__main__":
    main()
