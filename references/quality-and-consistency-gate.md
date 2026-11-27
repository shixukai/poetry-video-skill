# Quality & Cross-Episode Consistency Gate (`v1.0` Locked)

Before releasing ANY episode (`EP01`, `EP02`, `EP03`, ...), EVERY gate below MUST pass:

1. **Script & Causal Bridge Gate:**
   - Verified quote-first opening + explicit WHO/WHEN/WHY bridge immediately after Beat 1.
   - `check_consistency.py script <script.txt>` and `check_consistency.py polyphone <script.txt>` executed cleanly.
2. **Living Animation Frame QA Gate:**
   - Visually inspect `t0 / t1 / t2` frames of EVERY `LTX-2 19B` animated clip before assembly.
   - Zero foreground branch occlusion over faces/calligraphy, zero face melting, zero hallucinated text, zero blank right margin on narrative shots.
3. **Font & HyperFrames Engineering Gate:**
   - ComfyUI (`serve_heavy.py --stop`) stopped before HyperFrames launch; local `assets/vendor/gsap.min.js` bundled.
   - `check_consistency.py fonts <project>` returns `status: "passed", issues: []` (100% SIL OFL 1.1).
   - `hyperframes lint <project> --json` returns `errorCount: 0, warningCount: 0`.
4. **Final Encoded Video & Loudness Gate:**
   - `check_consistency.py video <final.mp4>` returns `passed`: `1920×1080`, `30/1 fps`, `h264`, `48000 Hz` stereo, `-15.5 ± 1.5 LUFS`, `<= -1.5 dBTP`.
   - Visually inspect a multi-panel decoded contact sheet extracted from the final encoded MP4.
5. **Cross-Episode Consistency Proof (3-Episode Series Gate):**
   - Generate a 3-episode side-by-side contact sheet (`check_consistency.py contact-sheet --inputs ep01.mp4 ep02.mp4 ep03.mp4`) verifying identical typography, seal style, caption zone, Direction B brushwork quality, and distinct episode color signatures, alongside identical `-15.5 ± 1.5 LUFS` loudness and identical CCTV-1 locked voice anchors.
6. **Audio Honesty Discipline:**
   - Always report instrument-measured metrics (LUFS, true peak, LRA, per-segment chars/sec, polyphone check) distinctly from human listening review, and invite user ear check on final mixes.
