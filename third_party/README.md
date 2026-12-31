# Third-Party Open-Source Anime, R15, VFX & Viral Shorts Modules

All packages below are **MIT-licensed**, copied cleanly with upstream `LICENSE` files preserved so `r15_studio/` and multi-format upgrades can import or adapt them without breaking `make_video.py` / `bounce/`.

| Folder | Upstream Source | License | What It Provides |
|---|---|---|---|
| `kimodo_retarget/` | [Chrrxs/kimodo-r15-retarget](https://github.com/Chrrxs/kimodo-r15-retarget) | MIT | Pure-Python BVH-to-R15 motion retargeter + Blender 4.2 comparison harness |
| `openrig_ik/` | [hildlabs/openrig-studio](https://github.com/hildlabs/openrig-studio) | MIT | 2-bone damped least-squares IK solver (`RightHand`/`LeftHand`/`RightFoot`/`LeftFoot`), R15 joint limits, foot locking, pose prompts |
| `kanzero_vfx/` | [KanzeroG/roblox-vfx-animation](https://github.com/KanzeroG/roblox-vfx-animation) | MIT | `vfx_blender.py` (`vfx_arc`, `vfx_ring`, `vfx_swirl`, `vfx_shell`, `vfx_cone`, `flipbook`, `draw_flipbook`) + Hollow Purple, impact frame, crater & camera punch specs |
| `easy_vfx/` | [VuxSussy/EasyVFX](https://github.com/VuxSussy/EasyVFX) | MIT | Procedural Blender slash/VFX generator (`make_vfx_pack.py`), alpha edge padding (`fix_texture_edges.py`), crisp VFX architecture notes |
| `toon_bridge_npr/` | [JerryXu52/Toon-Bridge](https://github.com/JerryXu52/Toon-Bridge) | MIT | Blender EEVEE cel/toon shader graphs (`Diffuse -> Shader to RGB -> Constant ColorRamp + Rim + Hard Specular -> Emission`) |
| `stylized_npr/` | [NoRoboto/claude-skills](https://github.com/NoRoboto/claude-skills) (`el4cteo/blender-stylized-npr` & `arjun988/camera-cinematography`) | MIT | Stylized NPR toon setup, inverted-hull outlines, custom face normals, camera shot language, audio beat detection (`beats.py`) & ducked mixer (`mix.py`) |
| `sakuga_kit/` | [qualixar/brief2mp4](https://github.com/qualixar/brief2mp4) | MIT | 24 fps sakuga timing (`onTwos`, `onThrees`), hit-strip & luminance cadence checker (`anime_check.py`), beat grid (`beat_grid.py`), SFX synthesizer (`sfx_synth.py`) |
| `viral_formats/` | [hackrloylord/roblox-shorts-skill-updated-v1.1](https://github.com/hackrloylord/roblox-shorts-skill-updated-v1.1) & [dillydog580/animate-roblox-characters](https://github.com/dillydog580/animate-roblox-characters) | MIT | 5 measured viral Roblox Shorts story structures (up to 17M views), 1.0–1.4s cut pacing, caption/number hooks, and R15/R6 Blender curve/contact audits |
