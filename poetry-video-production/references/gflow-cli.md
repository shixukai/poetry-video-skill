# Google Flow CLI (`gflow-cli`) Operations & Error-Prevention Guide

Contents: [1. Install & Config](#1-install-config-location--environment-variables) · [2. Network & Proxy](#2-network--proxy-setup-mandatory-labsgoogle-rule) · [3. Auth](#3-authentication--interactive-sign-in-rules) · [4. Preflight](#4-read-only-preflight-checks-zero-credits) · [5. 16:9 CLI Flags & Preprocessing Import](#5-exact-cli-flags-for-169-poetry-episodes) · [6. Browser Visibility & WAF Discipline](#6-browser-visibility-waf-discipline--credit-safety)

Verified against `gflow-cli v0.114.0` (`gflow` on `PATH`, Playwright `1.65.3`) as an **optional cloud alternative** to the primary Colab Pro+ GPU pipeline ([colab-cli.md](colab-cli.md)).

`gflow-cli` automates [Google Flow](https://flow.google.com) directly through the creator's own signed-in Google account session (Google AI Pro / Ultra Flow credits and daily image quotas) — no Gemini or Vertex AI API key is required. It is an unofficial browser-session tool subject to Google's Terms of Service and anti-automation WAF checks; treat Colab Pro+ full-precision (`LTX-2.3 22B BF16` / `Qwen-Image-2.1 BF16`) as primary and use `gflow-cli` only when explicitly chosen (Nano Banana stills, `omni-1.2` native `24 fps` clips; Veo models are not a supported production route).

---

## 1. Install, Config Location & Environment Variables

Install from PyPI with `uv` (Python 3.11+ and system Google Chrome required):

```bash
uv tool install gflow-cli
uv tool run --from gflow-cli playwright install chromium
```

- **Windows real config directory (`GFLOW_CLI_HOME`):** Via `platformdirs`, `gflow-cli` resolves its machine-wide home on Windows to **`%LOCALAPPDATA%\ffroliva\gflow-cli`** (not `%LOCALAPPDATA%\gflow-cli`). Its machine-wide `.env` lives at `%LOCALAPPDATA%\ffroliva\gflow-cli\.env` (verify actual loaded paths via `gflow doctor`).
- **Config precedence:** CLI flags > process environment variables > working-directory `.env` > `$GFLOW_CLI_HOME/.env` > built-in defaults.
- **Keep profiles and diagnostics out of git:** Never commit `profile_*` directories (they hold live Google session cookies), HAR captures, or `incidents/*/sensitive/` screenshots.

---

## 2. Network & Proxy Setup (Mandatory `labs.google` Rule)

Every Flow-related Google host must exit through the **same** network/proxy IP in a Google Flow–supported region:

- Core hosts: `flow.google.com`, **`labs.google`**, `aisandbox-pa.googleapis.com`, `accounts.google.com`, `myaccount.google.com`, `www.google.com` (reCAPTCHA Enterprise), `www.gstatic.com`, `lh3.googleusercontent.com`, `storage.googleapis.com`.
- **Why `labs.google` MUST be routed through the proxy even for `flow.google.com` accounts:**
  - `gflow auth login` initially opens `https://labs.google/fx/tools/flow?hl=en` (expected `HTTP 308 -> https://flow.google.com/?hl=en`).
  - `verify_flow_profile` probes `https://labs.google/fx/api/auth/session` first and expects **`HTTP 410 Gone`** before running the `myaccount.google.com` + `flow.google.com` fallback check. If split-routing on a transparent router/gateway omits `labs.google`, `httpx` hits `ConnectTimeout` and auth verification fails with `VERIFICATION_ERROR`.
  - Pre-check command (expect `HTTP 410` and `HTTP 308`):
    ```bash
    curl -sS -I --max-time 6 https://labs.google/fx/api/auth/session
    curl -sS -I --max-time 6 "https://labs.google/fx/tools/flow?hl=en"
    ```
- **Transparent gateway/router proxy vs. explicit local proxy:**
  - **Transparent gateway proxy (recommended when available):** Leave `GFLOW_CLI_BROWSER_PROXY` unset. Direct browserless credit reads (`GFLOW_CLI_WIRE_READS=1`) stay enabled.
  - **Explicit local/LAN proxy (e.g. Clash/v2ray without credentials):** Set `GFLOW_CLI_BROWSER_PROXY=http://127.0.0.1:<port>` in `$GFLOW_CLI_HOME/.env` **and** set `HTTPS_PROXY` / `HTTP_PROXY` to the **same** proxy in the shell or MCP client `env` block.
    - **Critical gotcha:** `gflow-cli` loads `.env` via `pydantic-settings` with `env_prefix="GFLOW_CLI_"` and `extra="ignore"`, so `HTTPS_PROXY` written inside `.env` is **ignored** by Python `httpx` — it must be exported as an actual environment variable.
    - **No proxy credentials:** `user:pass@` URLs are rejected at startup (exit `11`); let a local client hold upstream credentials.

---

## 3. Authentication & Interactive Sign-In Rules

```bash
gflow auth login --browser chrome
```

- **NEVER run `gflow auth login` from an unattended/hidden agent subprocess on Windows:** Non-GUI agent runners inherit `SW_HIDE` / `CREATE_NO_WINDOW`, causing Chrome to launch invisible (`MainWindowHandle = 0`) while holding the profile lock (`ProfileLease`). Have the creator run `gflow auth login --browser chrome` in their own visible terminal window.
- **Complete sign-in all the way to the Flow editor:** Signing in to Google alone is insufficient; stay in the opened Chrome window until the Flow workspace/projects page finishes loading. `gflow` detects the session, closes Chrome automatically (manual close also triggers on-disk verification), verifies the profile, and auto-names the default profile from the Google email local-part.
- **Never run concurrent commands against the same profile:** Same-profile contention fails fast with `ProfileLockedError` (exit `11`). Kill any stale `gflow-cli` Chrome process if a manual abort leaves the profile locked.

---

## 4. Read-Only Preflight Checks (Zero Credits)

Run these before submitting any paid video generation:

```bash
gflow auth                  # list saved profiles and default marker
gflow auth status           # verify active Flow session against Google
gflow credits user          # read Flow video credit balance (0 credits spent)
gflow doctor                # full health check (exit 0 = Overall: ok; exit 33 = issues found)
gflow models list           # print exact aliases, ref caps, durations, and retirement dates
gflow capabilities          # print what this installed build can drive on flow.google.com
```

- **Model retirement check:** Check the `retires on` column in `gflow models list` before pinning models; prefer `omni-1.2` for video and `nano2` / `nano-pro` for images.

---

## 5. Exact CLI Flags for 16:9 Poetry Episodes

**Five high-frequency CLI traps to avoid:**
1. **Default aspect ratio is `9:16`:** Always pass **`--aspect 16:9`** for poetry episodes on both `image` and `video` commands.
2. **Never use `-o` for output file paths:** `-o` / `--output` selects output format (`json|table|id`) and fails with exit `2` if given a path. Always use **`--out-file <path>`** (single deterministic file) or `--out <dir>` (images) / `--out-dir <dir>` (videos).
3. **Reuse one Flow project per episode:** Create one project (`gflow project create`) and pass `--project <project_id>` to avoid project churn and enable referencing catalogued in-project assets or `@Character` entities.
4. **`gflow image --out-file` silently rewrites `.png` to `.jpg`:** Flow serves Nano Banana images as `1376×768` JPEGs and `gflow` saves them with `.jpg` regardless of a `.png` suffix in `--out-file`. Always pass `.jpg` for `gflow image --out-file` and resolve the authoritative path from `images[0].local_path` in the `--json` stdout payload.
5. **PowerShell JSON parsing & `$pid` pitfall:** `gflow ... --json` prints clean JSON to **stdout** while writing structured diagnostic warnings (e.g., `client.context_cookie_seed_unavailable`, `auth_migrated_host_fallback_authenticated`) to **stderr**. Never merge `2>&1` before `ConvertFrom-Json` (or prefer a Python `subprocess.run(..., capture_output=True)` runner), and never store `project_id` in PowerShell's read-only automatic variable `$pid`.

### Importing Confirmed Preprocessing Packages (Skip Keyframe Regeneration)

When a confirmed preprocessing package exists at `$POETRY_VIDEO_PREPROCESS_DIR/<author>_<poem_title>/`:
- Do not regenerate keyframes in production for shots already supplied by `frames/<key>/first.png` and `last.png` (nor for the finale plate `refs/plates/<finale>/`).
- Follow the [zero-thumbnail invariant](../SKILL.md#invariants): copy the verified `1920×1080` PNGs (`frames/<key>/{first,last}.png` and clean `<package>/refs/plates/<finale>/{first,last}.png`) **byte-identically (`1:1`, e.g. `shutil.copy2`)** into a local subfolder inside the production workspace (e.g. `<episode_dir>/preprocess_frames/`) rather than passing NAS UNC paths (`\\server\...`) or mapped drives (`Z:\...`) directly to Chromium file upload inputs; never write back into `$POETRY_VIDEO_PREPROCESS_DIR`. Set `preprocess_frames_dir` in both manifests to that local folder.
- **Pre-upload verification gate:** Before calling `gflow video i2v`, verify that every staged local file matches `handoff.json`:
  ```bash
  python scripts/check_consistency.py preprocess-frames <episode_dir>/preprocess_frames \
    --preprocess-handoff <package>/qa/preprocess/handoff.json --manifest <manifest.json>
  ```
- Feed **both** `--initial-frame preprocess_frames/<key>_first.png --end-frame preprocess_frames/<key>_last.png` on BOTH locked-camera acting shots AND smooth camera-progression pairs (`slow_dolly_in`, `pull_back_reveal`, `lateral_track`, `pan_sweep`, `arc_orbit`, `follow_track`, `crane_rise`, `crane_descend`, `tilt_follow`, `rack_focus`) whenever both endpoints share the same continuous scene geography and lighting (keeping `--duration <= 10` and `<= 60°–90°` sweep/arc). For identical-still ambient shots (`first.png == last.png`), clean finale plates, or steep perspective/angle jumps that cause a mid-clip reframe hitch, pass `--initial-frame` only so `omni-1.2` maintains organic living motion.

### Keyframes / Stills (0 Video Credits — Daily Image Quota Only, Scratch / Extra Shots Only)

```bash
# Single 16:9 text-to-image (Nano Banana 2.1 default; use --model nano-pro for higher detail)
gflow image t2i "<prompt>" --aspect 16:9 --model nano2 --browser-visibility headed --transport ui_automation \
  --project <project_id> --out-file kf01.jpg --json

# Multi-reference 16:9 image-to-image (preserves --ref ordering; place char_style_anchor first for cast sheets)
gflow image i2i "<prompt>" --ref char_style_anchor.jpg --ref char_sheet_poet.jpg --ref scene_master.jpg \
  --aspect 16:9 --model nano2 --browser-visibility headed --transport ui_automation \
  --project <project_id> --out-file kf02.jpg --json
```

- Passing both `--browser-visibility headed --transport ui_automation` on `gflow image i2i` keeps both single-ref and multi-ref image calls on the headed UI route (`"route": "ui", "visibility": "headed"`) instead of WAF-sensitive `direct_http` (`video i2v` uses `--browser-visibility headed` and has no `--transport` flag).
- All stills generated via `gflow image` MUST still pass the exact same `art-bible.md` and `continuity-bible.md` QA gates (`style-prompt`, `footwear`, `character_face_qa.png`, `all_keyframes_qa.png`, `continuity_qa.png`) before any animation.

### Video Animation & Upscaling (Spends Flow Credits)

```bash
# Create one Flow project per episode (prints project_id)
gflow project create --title "<episode_slug>" --json

# Start-frame + end-frame I2V (same-frame acting OR smooth camera progression inside one continuous set; omni-1.2 caps at 10 s with --end-frame, 15 s without; ~3 credits/s at 720p)
gflow video i2v --initial-frame first.png --end-frame last.png \
  "In a single continuous shot, no scene cuts. Consider micro-detail, facial expression, gaze shift, and natural timing. Smooth slow dolly-in from the opening framing to the closing framing: [0-2s] <start posture and initiating micro-action>; [2-5s] <emotional beat: hesitation, breath, brow/gaze turn>; [5-8s] <settled closing pose matching the final frame with natural cloth/light lag>. Quiet natural ambient room sound only, no dialogue, no music." \
  --aspect 16:9 --model omni-1.2 --duration 8 --resolution 720p --browser-visibility headed \
  --project <project_id> --max-credits 50 --out-file raw_shot01.mp4 --json

# Start-frame-only I2V (prefer for steep perspective shifts where --end-frame triggers a mid-clip reframe hitch, identical-still ambient shots, or >10s scenic glides; supports --duration 3..15 on omni-1.2)
gflow video i2v --initial-frame first.png "<timecoded camera move + 3-beat physical acting prompt>" \
  --aspect 16:9 --model omni-1.2 --duration 8 --resolution 720p --browser-visibility headed \
  --project <project_id> --max-credits 50 --out-file raw_shot02.mp4 --json

# Reference-to-video (up to 7 refs on omni-1.2)
gflow video r2v "<positive physical motion>" --ref ref1.png --ref ref2.png \
  --aspect 16:9 --model omni-1.2 --duration 8 --resolution 720p --browser-visibility headed \
  --project <project_id> --max-credits 50 --out-file raw_shot03.mp4 --json

# Optional server-side 1080p upscale (0 credits; 4k spends credits) — CAUTION: uses direct_http RPC (`batchexecute:p0UkFb`), which frequently trips WAF HTTP 403 (`PUBLIC_ERROR_UNUSUAL_ACTIVITY`) even when headed UI `video i2v` succeeds! Only run if your exit IP passes `direct_http` cleanly; otherwise upscale 720p -> 1080p locally during conform.
gflow video upscale <media_id> --scale 1080p --browser-visibility headed --project <project_id> --out <clips_dir> --json
```

- **Measured `omni-1.2` output spec, audio stripping & `--end-frame` rule:**
  - Verified output at `--aspect 16:9 --resolution 720p --duration N`: **`1280×720`, `24.0 fps` (`24/1` CFR), `h264/yuv420p` (`I-B-B-B-P` `bframes=3` GOP), actual duration `N.032–N.037 s`, plus `1` synthesized ambient audio stream**, billed at **`3 credits/s`** (`18 credits` for `6 s`).
  - **Audio stripping & 1080p upscale:** Flow's synthesized ambient audio stream is automatically stripped (`-an`) and `1280×720` is Lanczos-upscaled to `1920×1080` during `stabilize_and_conform.py` (no manual pre-strip or `gflow video upscale` needed).
  - **Server-side `I-B-B-B-P` codec cadence vs. `check_consistency.py motion --fps 24`:** Flow's H.264 encoder allocates ~30–60× more bits to every 4th `P`-frame than to intermediate `B`-frames, producing a subtle `24/4 = 6.0 Hz` quantization refresh on static backgrounds; `check_consistency.py motion` verifies periodic judder on active moving pixels and estimates rigid camera motion via a 3×3 tile median so native `24 fps` Flow shots pass while real `24 -> 30` blending, pulldown, and global camera hitches still hard-fail.
  - **`omni-1.2` expressive prompting & timecoded acting beats (anti-wallpaper rule):** Never wrap every shot in `"Very slow, serene, continuous poetic motion ... Steady locked composition"` — that boilerplate flattens both facial acting and camera motion. Use `omni-1.2`'s native strengths on every narrative shot:
    1. Start with `"In a single continuous shot, no scene cuts. Consider micro-detail, facial expression, gaze shift, and natural timing."` (prevents `omni-1.2`'s default multi-cut auto-editing while unlocking subtle performance detail).
    2. State ONE motivated camera move matching `first.png → last.png` (`Smooth slow dolly-in`, `Gentle pull-back widening`, `Steady lateral tracking glide`, `Smooth crane rise`, `Smooth rack focus`, or deliberate `Composed still framing`) using the [approved view and fixed landmarks](../../shared/references/camera-recipes.md#verify-the-view-against-the-set).
    3. Structure the acting across **3 explicit timecoded beats** (e.g. `[0-2s]` start state + initiating gesture, `[2-5s]` hesitation / breath / brow & gaze turn, `[5-8s]` settled end state + cloth/flame/water lag) using observable physical behavior instead of abstract mood adjectives, with at most 2 dampening adverbs (`slowly/gently/softly`).
    4. End with `"Quiet natural ambient sound only, no dialogue, no music."`
  - **Same-frame acting vs. camera progression with `--end-frame`:** Pass `--end-frame` for BOTH same-frame acting AND smooth camera progressions (`slow_dolly_in`, `pull_back_reveal`, `lateral_track`, `crane_rise`, `rack_focus`) whenever `first.png` and `last.png` live in the same continuous 3D space and lighting (keeping `--duration` tightly matched to the action, typically `5–8 s`, never `> 10 s`). Omit `--end-frame` only when endpoints jump across incompatible 3D perspective angles that trigger a mid-clip reframe hitch (`velocity_hitch > 0.75 px`), or on identical-still ambient/finale plates.
  - **Short-distance locomotion & `--end-frame` overshoot ("moonwalk") guard:** When animating a short walking entrance or physical gesture with both `--initial-frame` and `--end-frame`, if `--duration` significantly exceeds the natural travel time (for example, a 2–3 s walk stretched across a 6 s clip with a brisk prompt), the subject can reach and overshoot the target position mid-clip and then slide backward ("moonwalk") during the final seconds to hit `--end-frame`. Match clip duration closely to physical travel distance (or specify a calm lead-in beat plus slow continuous forward-only steps), and **always inspect a dense `5–6 fps` zoomed frame strip** across the full clip on every walking, footstep, or hand-contact shot before accepting it.

### Mandatory `poetry-video-production` Compatibility Check (Native `"fps": 24` End-to-End)

- Always inspect every downloaded Flow MP4 with `ffprobe` for exact `width × height`, `r_frame_rate` / `avg_frame_rate`, and duration before passing it into `build_episode_master.py`.
- `omni-1.2` outputs **`24.0 fps`** and `1280×720` (`upscale --scale 1080p` resolves resolution, not frame rate). Because `poetry-video-production`'s `build_episode_master.py` and `check_consistency.py motion` enforce a **native-fps zero-judder master** and reject `24 -> 30 fps` frame-blended conversions by default (`framerate` / `minterpolate` introduce `6 Hz` periodic judder):
  1. **Recommended (supported natively by `build_episode_master.py`):** Set **`"fps": 24`** in BOTH `recitation_manifest.json` and `appreciation_manifest.json` and produce the entire episode clip pool at native `24 fps` via Google Flow. Run `build_episode_master.py --manifest <m> --plan-clips` on both manifests and take `max(recitation, appreciation)` `gflow_duration_s` for every shared shot. `build_episode_master.py` natively conforms at `24 fps`, runs `check_consistency.py motion --fps 24`, renders HyperFrames at `--fps 24`, and checks the master with `check_consistency.py video --fps 24` (zero fps conversion, zero judder).
  2. Never mix `24 fps` Flow clips into a `30 fps` Colab clip pool unless the creator explicitly authorizes a `24 -> 30 fps` policy (`allow_fps_conversion: true`, accepting judder).

---

## 6. Browser Visibility, WAF Discipline & Credit Safety

- **Headless vs. headed (`GFLOW_CLI_BROWSER_VISIBILITY=auto`):** Measured direct-HTTP shapes (e.g., `image t2i`, single-ref `image i2i`, single-frame `video t2v`/`i2v`, and `video upscale` RPC `batchexecute:p0UkFb`) mint reCAPTCHA tokens in `HeadlessChrome`; complex shapes (`image i2i` with multiple `--ref` files, `video i2v --end-frame`, multi-ref `video r2v`, `project create`, `character create`) open a visible headed Chrome window (positioned off-screen at `-30000,-30000` by default).
- **WAF / `PUBLIC_ERROR_UNUSUAL_ACTIVITY` (`WafRejectionError`, exit `10`, `charged: "no"`, `next_action: "wait"`):**
  - `HeadlessChrome` identifies itself honestly (not stealth) and may be refused with `HTTP 403` on shared or commercial proxy exit IPs even when all network endpoints return `HTTP 200` **and even immediately after a headed UI `video i2v --end-frame` call succeeds on the same profile** (verified empirically on `video upscale` `batchexecute:p0UkFb`).
  - **Empirical burst limit even in `--browser-visibility headed` UI mode:** Verified on `gflow-cli v0.109.0` that firing **5–6 consecutive `video i2v --end-frame` submits** (8 total Flow sessions inside ~25 min with `25 s` spacing and zero `video upscale` calls) still trips `PUBLIC_ERROR_UNUSUAL_ACTIVITY (gRPC 7)` on `batchexecute:nprQif`.
  - **Mandatory wave pacing for multi-shot episodes:** Do NOT fire 15–19 sequential Flow video submits back-to-back with `25 s` gaps. Batch in calm waves of **at most 3–4 clips per wave**, with **`45–60 s`** spacing between clips and a **`10–15 min`** breather between waves.
  - **STOP immediately on `WafRejectionError` — NEVER loop or auto-retry.** Repeated rejected submits raise per-profile WAF heat; once `batchexecute:p0UkFb` or `batchexecute:nprQif` trips HTTP 403, subsequent submits keep failing until cooldown clears — and on shared/commercial proxy exit IPs, even a `60+` minute wait may not clear the flag until the creator interactively uses `https://flow.google.com` or switches to a cleaner exit IP.
  - Sanctioned recovery & prevention steps: cool down **`30–60+` minutes** after a WAF hit, browse `https://flow.google.com` normally in desktop Chrome, always pass **`--browser-visibility headed`** (or `GFLOW_CLI_BROWSER_VISIBILITY=headed` in `.env`), skip `gflow video upscale` (`direct_http`) and perform `720p -> 1080p` upscaling locally during conform, or switch to a cleaner proxy exit IP (keeping login and generation on the same exit). If WAF persists mid-episode after several `24 fps` Flow shots have already passed QA, keep those approved `24 fps` Flow clips and fall back cleanly to Colab Pro+ `LTX-2.3` with **`--model ltx2.3 --fps 24 --cond-fps 25 --sampler euler`** for the remaining shots so the entire episode stays native `24 fps` end-to-end with zero frame-rate conversion ([colab-cli.md](colab-cli.md)).
- **Never double-charge credits:** Always inspect the `--json` error payload's `charged` (`yes` | `no` | `maybe`) and `next_action` (`retry` | `reauth` | `reconcile`) fields. Never blindly re-submit a video command when `charged` is `yes` or `maybe`; run `gflow data sync` / check the Flow project first.
- **MCP spend lockout:** When exposing `gflow-cli` to an AI agent over MCP (`gflow mcp run` or `gflow serve`), default to `gflow mcp run --no-spend` (or `GFLOW_MCP_NO_SPEND=1`) unless explicit video-credit spending is approved.
