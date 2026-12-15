---
name: setup
description: First-time setup for the Town Story Engine, explained like to a total beginner. Checks the computer, installs what is missing (Python packages, FFmpeg, Blender), picks a voice, and makes a test video to prove it works. Use when the user is new, says "set me up", "get started", "install", "how do I start", "does it work", when settings.json does not exist yet, or when anything fails because a program is missing.
---

# Setup: get a beginner from zero to their first video

The person may be 12 years old and has maybe never used a terminal. Your job: do everything you can yourself, explain
each step in one or two plain sentences, and only ask them to do the things you truly can't (click an installer,
approve something, sign in on a website).

**Tone:** warm, short, simple. Use "we". No jargon. Never paste a wall of text. Never paste error messages at them:
explain the problem in one sentence and fix it.

## Step 0: say hi and set expectations

Say something like:

> Hi! I'll get everything ready so you can make "In this town..." videos. I'll check your computer, install a
> couple of free programs, and then make a short test video. It takes about 10-20 minutes, mostly waiting.
> I'll tell you if I need you to click anything.

## Step 1: check the computer

Run `python setup_check.py` (from this folder).

- If `python` is not found at all: they need Python. On Windows, try `py setup_check.py` first. If neither works:
  - Windows: run `winget install -e --id Python.Python.3.12` yourself (tell them a window may ask "Do you want to
    allow this app to make changes?" and to click **Yes**). Then tell them to **close Claude completely and open
    it again** (so it can see Python), open this same folder, and say "continue setup".
  - Mac: `brew install python@3.12` if `brew` exists; otherwise send them to https://www.python.org/downloads/
    ("click the big yellow Download button, open the file, click Continue until it's done").
- Read the output. Each line is `[OK]`, `[MISSING]` (must fix) or `[OPTIONAL]` (fine to skip).

## Step 2: fix what is missing

Tell them in one line what's missing and that you'll install it, then run `python setup_check.py --fix`.

What `--fix` does and what to tell the person:

| missing | what happens | tell them |
|---|---|---|
| Python packages | installed with pip automatically | "Installing the helper programs. The voice is a big download (a few GB), so this part takes a while." |
| FFmpeg | `winget install Gyan.FFmpeg` (Windows) / `brew install ffmpeg` (Mac) | "Installing FFmpeg, the free tool that glues the pictures and sound into a video." |
| Blender | `winget install BlenderFoundation.Blender` (Windows) / `brew install --cask blender` (Mac) | "Installing Blender, the free 3D program that draws the video. It's big (about 400 MB), so this can take a few minutes." |

If winget/brew isn't available or the install fails, walk them through it by hand, one click at a time:

**Blender by hand:** "Go to https://www.blender.org/download/ and click the big blue Download button. When it's
downloaded, open the file and click Next, Next, Install, Finish (keep all the normal settings). Tell me when it's
done!" Then run the check again. If Blender is installed somewhere unusual (Steam, a portable folder), find the
`blender.exe` path (look in `C:\Program Files\Blender Foundation\`, Steam's `steamapps\common\Blender`) and put it in
`settings.json` under `"blender"`.

**FFmpeg by hand (Windows):** open PowerShell yourself and run `winget install Gyan.FFmpeg`. If winget is missing,
tell them to install "App Installer" from the Microsoft Store, then try again.

**"Installed but not found":** new programs are only seen by new windows. Tell them: "Almost there! Please close
Claude completely, open it again, open this same folder, and type: continue setup."

Run `python setup_check.py` again until it says **ALL READY**.

## Step 3: pick a voice

Explain the two choices in plain words, and recommend the free default:

| choice | cost | what it's like |
|---|---|---|
| **Chatterbox (default)** | free, no account | runs on your own computer; copies a short recording you give it; downloads a model once |
| **ElevenLabs** | free plan ~10 min/month, then paid | the most realistic voices; needs a free account and key |

- Default: keep `"provider": "chatterbox"` in `settings.json`. The narrator is a recording at
  `assets/verity_ref.wav` - 5-10 seconds of one clear voice, and it *is* the voice every video uses. If that
  file is missing, ask them for one (a phone voice memo is fine) or walk them through recording it, then save
  it there. To list the choices: `python audio_tools/make_voice.py --list`.
- **Warn them about the first download:** "The voice is a big download the first time (a few GB, mostly
  PyTorch). It only happens once, so this is the slow part." Then run `python setup_check.py --fix` and wait.
- **Testing without any of that:** `TTS_DRY_RUN=1 python audio_tools/make_voice.py <clip_folder>` writes one
  second of silence instead of generating anything - handy if the download or the GPU is the problem.
- ElevenLabs: tell them: "Go to https://elevenlabs.io, make a free account, click your profile picture, then
  **API Keys**, then **Create API Key**. Copy it. Then open the file `keys.env` in this folder (I'll open it for
  you) and paste it after `ELEVENLABS_API_KEY=`. Save it. Don't paste the key here in the chat." Open `keys.env`
  for them if you can. Then set `"provider": "elevenlabs"` in settings.json.

Never ask for, print or repeat a key. If the voice fails, `make_voice.py` falls back to the other one on its own.

## Step 4: the test video

Say: "Now let's make a quick test video to prove everything works. It takes about 1-5 minutes."

Run `python make_video.py demo` (run it in the background if your tool allows long commands; it prints progress).

- When it finishes, tell them where it is: `bounce/clips/demo/out.mp4`, and open the folder or file for them if
  you can. Say: "Open it and have a look and a listen! It's a small test version; real videos are full HD."
- You can look at `bounce/clips/demo/sheet_01.jpg` yourself to confirm the picture is right. You can't hear audio:
  ask them whether the voice sounds OK.
- If it fails: read the error, fix the cause (usually a missing program: back to Step 2), and run it again.
  Common ones:
  - "Blender was not found": Step 2.
  - "No voice could be made": `assets/verity_ref.wav` is missing (ask them for a 5-10 s recording) or there is
    no internet for the first download.
  - Render takes forever / computer freezes: set `"render_jobs": 1` in settings.json.

## Step 5: what's next

Finish with something like:

> You're all set! 🎉 Here's what you can do now:
> - **Make a video:** just tell me an idea, like "In this town, if you lie, your nose grows", or paste a script.
> - **Get ideas:** say "give me video ideas".
> - **Make a character:** say "make a new character" (see the cast: assets/cast_lineup.jpg).

Don't explain all the commands. They talk to you; you run the commands.
