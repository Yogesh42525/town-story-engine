# Town Story Engine 

Based on [CocajolaOffical/town-story-engine](https://github.com/CocajolaOffical/town-story-engine) — full credit for the core engine goes to **@CocajolaOfficial**.  
Modified by **@soham-commit**

### What's Changed
* **100% Free with OpenCode:** Works with OpenCode and free models instead of requiring Claude Pro (as specified in original repo).
* **Voice Cloning:** Uses **Chatterbox TTS** (`assets/verity_ref.wav`) instead of Edge-TTS.
* **NVIDIA GPU Rendering:** Added `RENDER_ENGINE=CYCLES` with GPU-only OptiX support (tested for Kaggle `GPU T4 x2`) alongside local EEVEE.
* **Better Captions:** Drop any font at `assets/fonts/UseFont.ttf` and adjust vertical height per beat with `caption_y`.

---

## Quick Method (start here, 15 mins prep) 

1. Install **OpenCode** ([opencode.ai](https://opencode.ai)) and pick any free model.
2. Open this folder in OpenCode and run:
   ```text
   Analyse the .claude/skills folder and report
   ```
   

# Making Videos
Just tell OpenCode what you want:
"Make a video: in this town, every time you lie, your nose grows."
"Here's my script: ..."
"Make a new character: a gym coach with a beard."
# License
MIT License (see LICENSE). Third-party assets (Roblox models, Kenney/BigSoundBank SFX, ambientCG textures, Fredoka & Montserrat fonts) keep their original licenses. 
