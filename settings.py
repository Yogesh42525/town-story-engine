"""Shared settings: settings.json (your choices), keys.env (your private keys), and where Blender is.

settings.json and keys.env live next to this file. Both are optional: anything missing uses the defaults below.
keys.env is never uploaded anywhere by these tools and is listed in .gitignore.
"""
import glob
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(ROOT, "settings.json")
KEYS = os.path.join(ROOT, "keys.env")


def gpu_here():
    """Is there an NVIDIA GPU? Checked without importing torch - it may not be installed yet."""
    if os.environ.get("COLAB_GPU"):
        return True
    if os.path.exists("/dev/nvidia0") or os.path.exists("/dev/nvidiactl"):
        return True
    return bool(shutil.which("nvidia-smi"))


def default_jobs():
    """How many Blender instances to run at once when settings.json says "auto".

    Kaggle (T4 x2, 16 GB) -> 4, a single-GPU cloud box like Colab -> 2, CPU-only -> 1. A 12 GB
    runtime must never meet a pile of Blenders at once, so the answer follows the hardware."""
    if os.path.isdir("/kaggle"):
        return 4
    return 2 if gpu_here() else 1


DEFAULTS = {
    "voice": {"provider": "chatterbox", "speed": 1.1, "ref_wav": "assets/verity_ref.wav",
              "exaggeration": 0.55, "cfg_weight": 0.55,
              "elevenlabs_voice": "TX3LPaxmHKxFdv7VOQHJ"},
    "blender": "",
    "render_jobs": "auto",   # "auto" = 4 on Kaggle / 2 with a GPU / 1 on CPU-only; or write a number
}


def load():
    cfg = json.loads(json.dumps(DEFAULTS))
    if os.path.exists(SETTINGS):
        mine = json.load(open(SETTINGS, encoding="utf8"))
        for k, v in mine.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    # "auto" (or a typo) -> whatever this machine can safely run; an explicit number always wins
    try:
        cfg["render_jobs"] = default_jobs() if cfg.get("render_jobs") in (None, "", "auto") \
            else int(cfg["render_jobs"])
    except (TypeError, ValueError):
        cfg["render_jobs"] = default_jobs()
    return cfg


def key(name):
    """A key from the environment or from keys.env (lines like NAME=value). Never printed."""
    if os.environ.get(name):
        return os.environ[name].strip()
    if os.path.exists(KEYS):
        for line in open(KEYS, encoding="utf8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == name and v.strip().strip('"'):
                    return v.strip().strip('"')
    return None


def blender_exe(required=True):
    """Find Blender: settings.json "blender", the BLENDER env var, PATH, then the usual install folders."""
    cands = [load().get("blender") or "", os.environ.get("BLENDER", ""), shutil.which("blender") or ""]
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("LOCALAPPDATA", "")):
            cands += sorted(glob.glob(os.path.join(base, "Blender Foundation", "Blender*", "blender.exe")),
                            key=_ver, reverse=True)
        cands += sorted(glob.glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "WindowsApps",
                                               "BlenderFoundation.Blender*", "Blender", "blender.exe")), reverse=True)
        cands += sorted(glob.glob(r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe"))
    elif sys.platform == "darwin":
        cands += ["/Applications/Blender.app/Contents/MacOS/Blender",
                  os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender")]
    else:
        cands += ["/usr/bin/blender", "/snap/bin/blender"]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    if required:
        sys.exit("Blender was not found. Install it free from https://www.blender.org/download/ "
                 "(or run: python setup_check.py) and try again.")
    return None


def _ver(path):
    import re
    m = re.search(r"Blender\s*([\d.]+)", path)
    return tuple(int(x) for x in m.group(1).split(".") if x) if m else (0,)
