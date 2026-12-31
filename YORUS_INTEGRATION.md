# Yoru Skills Integration Guide

This repo includes **19 Ubuntu/Blender-compatible skills** from [yorusd1/yoruskills](https://github.com/yorusd1/yoruskills), installed under `.gemini/skills/` for use with **Antigravity (Gemini + Nano Banana 3)** instead of Claude Code.

Your original 4 skills (`make-town-video`, `new-character`, `setup`, `town-story-scripts`) and all engine code (`make_video.py`, `bounce/`, `blender/`) are **untouched**.

Upstream licensing and source notices are preserved inside each skill folder and at [docs/yoruskills/LICENSE.md](docs/yoruskills/LICENSE.md) and [docs/yoruskills/SOURCES.md](docs/yoruskills/SOURCES.md).

> **Important note on `lowpoly-tree-generation`:** Generated outputs (tree models, textures, worlds) have a commercial-use exception, while the toolkit itself is licensed under PolyForm Noncommercial 1.0.0 / CC BY-NC-SA 4.0. Check its `LICENSE.md` before redistributing the kit.

---

## 1. Installed Skills (19) & Pipeline Mapping

| Skill (`.gemini/skills/<name>`) | Purpose | R6 (`town-story-engine`) | Future R15 (`r15_studio/`) |
|---|---|---|---|
| `roblox-anime-character` | Concept art → modeled & rigged blocky/muscular anime character in Blender (bring Nano Banana 3 for concept/paint/face) | Optional: style reference for R6 upgrades (`new_character.py` remains standard) | **Primary** hero/villain builder (blocky/muscular R15) |
| `roblox-anime-wardrobe` | Tailored & UV-painted outfits and separate heads on blocky Roblox bodies | Fits R6 outfit/clothing texture upgrades | **Primary** outfit & head pipeline |
| `uv-guided-texturing` | Sends UV layout + edge guide + style ref to an image-editing model (Nano Banana 3) | Upgrade `body.png` atlases and prop/set textures | **Primary** texture/atlas painter |
| `prompt-to-animation` | One-sentence prompt → 12 image-model key poses → posed Blender rig | Reference for key-pose planning (requires adaptation for R6 `bounce/`) | **Primary** fight/combo animator *(see caveats below)* |
| `video-model-to-editable-animation` *(upstream name for `video-to-editable-animation`)* | Reference clip or drawn keyframes → editable Blender Actions with overlay/contact checks | Reference timing/pose audit | **Primary** Action polish & contact/grip checks |
| `keyframe-coach` | 12 principles of game animation, spacing, arcs, overlap, and audits in Blender | Direct polish guidance for Shorts beats | **Primary** fight feel & loop/root-motion audit |
| `3d-generalist` | Full Blender Shorts/storytelling studio workflow (staging, lighting, camera, QA) | Direct complement to `make-town-video` & `STORY_PIPELINE.md` | Scene assembly, camera, lighting, QA |
| `blender-character-workflow` | Armatures, skinning, facial rigs, IK/FK, and deformation validation in Blender | Facial/head rig upgrades | **Primary** R15 deformation & export checks |
| `model-characters` | 2D image/turnaround → low-poly/stylized/chibi 3D character mesh | Optional custom NPCs/creatures | Hero/boss base meshes |
| `blender-image-to-3d` | Reference images → game-ready Blender 3D assets (props, chars, sets) | Town props & set upgrades (`bounce/render/setlib/`) | Arena props, weapons, bosses |
| `sculpt-models` | Organic sculpting (heads, rocks, cliffs, worn props) in Blender | Stylized props/terrain | Arena rocks, hair sculpts, hero details |
| `reference-modeling` | Measured-proportion modeling from photos/drawings in Blender | Real-world town props & landmarks | Weapons, gear, hero props |
| `game-asset-modeling` | Engine-ready Blender assets, triangle budgets, pivots, UVs, glTF export | Set/prop optimization | **Primary** reusable asset pipeline |
| `capybala-object-anatomy` | Proportion/component breakdowns for buildings, street scenes, furniture, cars | Direct upgrade guide for town sets | Arena/town architecture blockouts |
| `environment-artist` | Modular kits, buildings, terrain, vegetation, and storytelling scenes in Blender | Direct upgrade guide for town sets | **Primary** modular fight arenas |
| `lowpoly-tree-generation` | Species-specific optimized Blender trees & cutout leaf cards | Direct upgrade for park/suburb/street sets | Arena foliage & outdoor backdrops |
| `vehicle` | 1:1 rigged, game-ready vehicles in Blender from reference views | Street/bus/car prop upgrades | Chase/arena vehicles |
| `use-3d-software` | Reference steps for Blender/`bpy`, shaders, rigging, animation, GLB/FBX/USD | General `bpy` & shader reference | General `bpy` & export reference |
| `yoru-game-sfx` | Sound-cue design, layering, blind listening, and onset timing checks | Direct complement to `audio_tools/` & `assets/sfx/` | Impact/slash/power SFX planning |

---

## 2. Skipped Skills (10) & Why

| Skipped Skill | Reason | Future Alternative |
|---|---|---|
| `stylized-niagara-vfx` | Unreal Engine 5.8 Niagara (Windows-only) | Build **Blender-native VFX** (eevee/cycles shader cards, trails, mesh bursts) later |
| `niagara-to-roblox` | Unreal Engine 5.8 + Visual Studio C++ + Roblox Studio (Windows-only) | Keep effects Blender-native for video rendering |
| `sword-slash-vfx` | Unreal Engine 5.8 Niagara (`scripts/niagara.py`) | Port the blade-tracking / ribbon-trail idea to Blender Python later |
| `video-to-roblox-mocap` | Requires local GPU and gated RGB MoCap body models | Use `prompt-to-animation` + `video-model-to-editable-animation` with Nano Banana 3 keyframes |
| `yoru-game-gui` | Roblox Studio / interactive game UI skill (not needed for headless video rendering) | Add later only if building interactive Roblox places |
| `scenario-zbrush-character-creature` | Maxon ZBrush 2026 desktop app (unavailable on headless Ubuntu) | Use `sculpt-models` / `model-characters` in Blender |
| `scenario-zbrush-expert` | Maxon ZBrush 2026 desktop app | Use `use-3d-software` (Blender) |
| `scenario-zbrush-paint-render` | Maxon ZBrush 2026 desktop app | Use `uv-guided-texturing` + Blender shaders |
| `scenario-zbrush-retopology-export` | Maxon ZBrush 2026 desktop app | Use `blender-character-workflow` / `game-asset-modeling` |
| `scenario-zbrush-sculpting` | Maxon ZBrush 2026 desktop app | Use `sculpt-models` in Blender |

---

## 3. Compatibility Caveats for This Workspace

- **Blender version:** This cloud workspace runs **Blender 4.2.23 LTS** (`~/.local/blender/blender`). A couple of upstream skills (`prompt-to-animation`, `sculpt-models`) mention Blender 5.x APIs — test any helper scripts against 4.2.23 LTS before relying on them in batch jobs.
- **`prompt-to-animation` rig helper:** Upstream `prompt-to-animation` references rig-builder scripts inside `video-to-roblox-mocap` (which is intentionally skipped here). When setting up `r15_studio/`, provide a lightweight Blender 4.2-compatible R15 rig helper instead of pulling in the gated MoCap models.
- **Image generation:** Where upstream skills mention Claude/Codex image tools, use **Nano Banana 3** (or Gemini image generation) for concept art, UV paint passes, faces, and 12-pose sheets.
- **Existing R6 pipeline stays isolated:** `make_video.py` and `bounce/` expect R6 joints (`Torso`, `Head`, `Left Arm`, `Right Arm`, `Left Leg`, `Right Leg`). Keep R15 fights and custom-mesh characters in a separate `r15_studio/` directory until you explicitly decide to unify them.
