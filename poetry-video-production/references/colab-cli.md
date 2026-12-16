# Google Colab CLI (`google-colab-cli`) Operations & Error-Prevention Guide

Verified against `google-colab-cli v0.8.0` (`colab` on `PATH` or `$POETRY_COLAB_CLI`). Read this before provisioning or running any headless Colab GPU workflow so agents never hit invalid CLI flags, interactive hangs, silent timeouts, or lost clips.

## 1. Preflight, Version & Auth Checks

Run these read-only checks before allocating any GPU:

```bash
colab version      # check installed CLI version
colab update       # check if a newer google-colab-cli release is available
colab whoami       # inspect active Google account, scopes, and token expiry
colab sessions     # list live server-side sessions and auto-prune stale local entries
colab usage        # check account compute-unit balance and burn rate
```

- **There is NO `colab list` subcommand.** Always use `colab sessions` (lists all active server assignments) or `colab status [-s <name>]` (shows hardware, `IDLE`/`BUSY`, and last execution).
- **Never confuse `colab whoami` / `--auth` with `colab auth`.** `colab auth` injects *VM-side* GCP credentials interactively and hangs unattended agents. CLI authentication uses the global `--auth <oauth2|adc>` flag before the subcommand.
- **Never touch unrelated user sessions.** Only operate on and stop session names created for the current episode.

## 2. Global Flags & Multi-Worker Session Isolation

Global CLI options (`--config`, `--auth`, `--client-oauth-config` / `-c`, `--logtostderr`) MUST appear **before** the subcommand:

```bash
# Correct: global --config before subcommand
colab --config /path/to/worker_b.json new -s ep-worker-b --gpu L4
colab --config /path/to/worker_b.json exec -s ep-worker-b -f job.py --timeout 0
colab --config /path/to/worker_b.json stop -s ep-worker-b

# Wrong (exits with "No such option"):
# colab new --config /path/to/worker_b.json -s ep-worker-b --gpu L4
```

- Default session state lives in `~/.config/colab-cli/sessions.json`. Never edit it by hand.
- When splitting a batch across **two or more parallel Colab GPUs**, give every extra worker its own scratch `--config <path>` file so concurrent `colab` processes never race or clobber session state.

## 3. Provisioning (`colab new`) — Valid GPU/Shape Rules & Retries

```bash
colab new -s <session_name> --gpu G4
```

- **Always pass `-s <session_name>`.** Omitting `-s` creates a random 6-hex session name that makes later commands ambiguous.
- **Exact supported `--gpu` values:** `G4`, `H100`, `A100`, `L4`, `T4` (and `--tpu`: `V5E1`, `V6E1`). An unrecognized `--gpu` string silently falls back to `A100`.
- **Single-shape GPUs MUST NOT pass `--high-mem`:**
  - `G4`, `L4`, `V5E1`, and `V6E1` only offer a single machine shape. Passing `colab new --gpu G4 --high-mem` fails immediately with `HTTP 400 Bad Request`.
  - Use bare `--gpu G4` or `--gpu L4`. Reserve `--high-mem` strictly for `A100`, `T4`, or CPU runtimes.
- **NEVER disable assign retries (`COLAB_CLI_ASSIGN_RETRIES=0`):**
  - Colab's `POST /tun/m/assign` frequently returns a transient `HTTP 503 Service Unavailable` after ~30 s while backend allocation is still finishing.
  - The CLI's built-in retry loop (default `COLAB_CLI_ASSIGN_RETRIES=3`) reconciles the pending `nbh` via `GET /tun/m/assign` and claims the provisioned VM. Setting retries to `0` aborts healthy allocations.
- **Capacity fallback ladder:** Try `--gpu G4` first → if persistent `503 Service Unavailable` after retries, fall back to **bare `--gpu A100`** (omit `--high-mem`, as `shape=hm` often hits `503` while standard `A100` allocates cleanly with 40–80 GB VRAM / 83 GB RAM) → `--gpu L4` (optionally split across two `--config`-isolated workers). Avoid launching two `colab new` calls simultaneously in the exact same second on the same account; stagger parallel worker allocations by a few seconds.

## 4. Executing Code (`colab exec` & `colab ssh`)

`colab exec` does **NOT** accept inline code flags (`-c`, `-e`, `--code`) or a positional Python code string — all of those fail immediately with `No such option` or `Got unexpected extra argument(s)`.

Use one of the three valid invocation forms:

```bash
# 1. Preferred: execute a local Python file directly on the VM (no manual upload required)
colab exec -s <name> -f local_script.py --env SHOT_KEY=kf01 --timeout 0

# 2. Piped stdin for short Python one-liners
# bash:
echo 'import torch; print(torch.cuda.get_device_name(0))' | colab exec -s <name>
# PowerShell:
'import torch; print(torch.cuda.get_device_name(0))' | colab exec -s <name>

# 3. One-shot shell command (when SSH key/client is configured)
colab ssh -s <name> -- 'nvidia-smi --query-gpu=name,memory.total --format=csv,noheader'
# Fallback if ssh is unavailable or returns HTTP 429:
echo '!nvidia-smi' | colab exec -s <name>
```

### Silence Timeout, PowerShell Buffering & WebSocket Drops

- **Always pass `--timeout 0` for long jobs.** `colab exec` defaults to `--timeout 30.0` seconds *without output*. Any silent `curl`, `pip install`, model load, or ComfyUI render will be killed at 30 s unless you pass `--timeout 0` **and** print flushed progress heartbeats (`print(..., flush=True)`) every 10–45 s.
- **Avoid PowerShell stdout buffering:** Never wrap a multi-minute `colab exec` in `$out = colab exec ... 2>&1`, which buffers 100% of stdout until exit and hides live progress or stalls. Always stream live:
  ```powershell
  colab exec -s <name> -f bootstrap.py --timeout 0 2>&1 | Tee-Object -Variable bootOut
  ```
- **Handle transient WebSocket disconnects without double-queuing or hanging:** Long `colab exec` sessions occasionally drop with `RuntimeError: Connection was lost.` / `WebSocketConnectionClosedException` while the remote ComfyUI process keeps running on `127.0.0.1:8188`. On Windows, `colab.exe` can hang on process exit after printing `RuntimeError: Connection was lost.` (dead WebSocket thread join), causing a bare `subprocess.run()` to stall indefinitely. Wrap per-clip `colab exec` calls in a streaming `Popen` watchdog that immediately kills `colab.exe` upon seeing `RuntimeError: Connection was lost.` (or after ~240 s of stdout silence), retries up to 4× after a 3–8 s cooldown, and has the remote script inspect `http://127.0.0.1:8188/queue` and `/history` (or existing verified outputs) before submitting a duplicate job.
- **Kernel persistence & recovery:** Every `colab exec` reattaches to the same Jupyter kernel in `/content` (`--env KEY=VALUE` prepends Python `os.environ` assignments, so do not combine `--env` with `%%bash`). If the kernel wedges, run `colab restart-kernel -s <name>` to reset Python state while keeping all files on `/content`.

## 5. Interactive Commands Banned in Unattended Agents

**NEVER run these from an unattended agent** — they expect an interactive TTY or browser OAuth and will hang indefinitely:

- `colab drivemount`
- `colab auth`
- `colab repl` (without piped EOF)
- `colab ssh -s <name>` (bare, without `-- <cmd>`)

### Headless Model Staging (No Drive Mount Required)

Instead of calling `colab drivemount`, stage model weights directly onto Colab's fast local NVMe (`/content/models_active`):

1. Query Hugging Face metadata (`https://huggingface.co/api/models/<repo>?blobs=true`) to obtain exact byte sizes.
2. Download fresh weights with 8-stream `aria2c -c -x 8 -s 8 -k 8M --console-log-level=error --summary-interval=0` (achieves 300–600 MB/s on Colab; ~3 min for the ~56 GB LTX-2.3 22B bundle) and resume partial files with `curl -C -`, printing live progress (`GB / % / MB/s`) every 10 s under `colab exec --timeout 0`.
3. Verify exact file size before launching ComfyUI. (Only read `$POETRY_COLAB_MODELS_DIR` if the user explicitly pre-mounted Drive in an interactive session.)
4. Match ComfyUI launch flags to actual GPU VRAM (`nvidia-smi`):
   - `>= 65 GB` (`G4`, `H100`, `A100-80GB`): `--highvram` (`960×544 → 2×`).
   - `22.5–40 GB` (`L4`, `A100-40GB`): `--fast-disk --reserve-vram 1.5` (`768×448 → 2×` on L4 24 GB / 53 GB RAM so the 43 GB BF16 checkpoint + 12.3 GB Gemma-3 FP8 never OOM system RAM).

## 6. File Transfer, Warm-VM Re-rolls & Anti-Eviction Persistence

Exact argument order (note local/remote flips between `upload` and `download`):

```bash
colab upload   -s <name> <local_path>  <remote_path>
colab download -s <name> <remote_path> <local_path>
```

- **Never run multi-clip ComfyUI queues through `trycloudflare.com` quick tunnels** (prone to transient `HTTP 502` / `530` disconnects mid-batch), and **never wait until all clips finish on Colab to pull one giant zip** (VM reclamation around ~5 h wipes `/content` and loses every un-downloaded clip).
- **Recommended hybrid per-clip pattern:**
  1. Pre-resolve all continuity prompts locally (`gen_ltx2_i2v.py --continuity-spec ... --print-prompt`) and upload one compact keyframe+prompt zip (`colab upload -s <name> bundle.zip /content/bundle.zip`). Carry the [approved view](../../shared/references/camera-recipes.md#verify-the-view-against-the-set) into the remote call (`--planned-view`); do not infer it from action verbs. Pack only the exact byte-identical native `1920×1080` PNGs allowed by the [zero-thumbnail invariant](../SKILL.md#invariants) (`frames/<key>/first.png` and clean `refs/plates/<finale>/first.png` — never resize, JPEG-recompress, or include overview grids, QA boards, covers, or NAS sidecars). Run `python scripts/check_consistency.py preprocess-frames <bundle_frames_dir> --preprocess-handoff <package>/qa/preprocess/handoff.json --manifest <manifest.json>` locally before zipping and uploading.
  2. Render **one clip per `colab exec --timeout 0`** against Colab's own `http://127.0.0.1:8188`, normalize to 1080p native CFR (`30 fps` default, or `24 fps` when finishing a native `24 fps` Flow episode) on Colab, verify `ffprobe nb_read_frames == length`, and mirror the final clip to `/content/outputs/<subdir>/`.
  3. **Download immediately after each clip completes:** prefer a fast (~2 s) Bearer-authenticated HTTPS `/view` pull over a local proxy tunnel with automatic fallback to `colab download -s <name> /content/clips/<clip> <local>.dl`.
  4. **Atomic overwrite safety:** `colab download` may skip overwriting existing local files or leave partial files on disconnect. Always delete any stale `.dl` temp file first, download into `<clip>.dl`, verify `ffprobe nb_read_frames == expected_length`, then atomically replace via `os.replace(tmp_dl, dst)`.
- **Warm-VM bundle re-extraction guard:** When uploading an updated `bundle.zip` to re-roll failing clips on an already-bootstrapped VM, the remote render script must check `bundle_zip.stat().st_mtime > extracted_manifest.stat().st_mtime` (not merely `not extracted_manifest.is_file()`) and refresh `os.utime(extracted_manifest, None)` after extracting — otherwise the warm VM silently re-runs stale prompts and seeds. Ensure per-shot overrides fall back to top-level config defaults (`shot.get("cond_fps", cfg.get("cond_fps"))`, where an unset value matches `--fps`; reserve `25.0` for pulldown/twos re-rolls, never hardcode it as a blind fallback).

## 7. Mandatory Teardown & Verification

Idle Colab VMs continuously burn compute units. Stop every session created for this episode and confirm shutdown promptly after download, allowing only [Gate 3’s immediate clip checks and failed-clip retries](../../shared/references/quality-and-consistency-gate.md), including those for [first-view clips](../../shared/references/quality-and-consistency-gate.md#first-view-check). Never keep workers idle. Stop and verify immediately on user abort, fatal error, download failure or failed integrity check:

```bash
colab stop -s <session_name>
colab --config /path/to/worker_b.json stop -s <worker_b_name>   # if parallel worker used
colab status
colab --config /path/to/worker_b.json status
```

For single self-contained one-shot scripts that need no follow-up re-rolls, `colab run --gpu <GPU> script.py [args...]` automatically runs `new` + `exec` + `stop` even when the script exits non-zero.

## Keyframe compute profiles

Applies to scratch episodes or creator-approved extra shots generated with `scripts/gen_qwen21_keyframes.py` (skip for shots supplied by a confirmed preprocessing package).

- **Port legend:** `:8190` = local 16 GB Qwen worker; `:8191` = local heavy LTX-2 worker (never run Qwen Q6_K here); `:8188` = Colab-internal ComfyUI. Because `gen_qwen21_keyframes.py --url` defaults to `http://127.0.0.1:8190` even under `--profile colab_highspec`, **always pass `--url` and `--token` explicitly on Colab** (or set `AIPIPE_COMFY_URL` / `AIPIPE_COMFY_TOKEN`).
- **Colab Pro+ High-Spec (`--profile colab_highspec` on 96 GB G4 / 80 GB H100 / A100 — primary):**
  - Models (`Comfy-Org/Qwen-Image-2.1` full BF16, zero GGUF/INT8 quantization): `qwen_image_2.1_bf16.safetensors` (~14.2 GB), `qwen3vl_8b_bf16.safetensors`, `qwen_image_2.1_vae_bf16.safetensors`.
  - Sampling: `resolution = 1536` (`2048 × 1152` 2K for `16:9` `image_1`), `steps = 36`, `QwenImage21Cache` on GPU with `dtype = "default"`. Optional polish: `SeedVR2 7B Full FP16` (`seedvr2_7b_sharp_fp16.safetensors`) on wide landscapes.
- **Local 16 GB VRAM offline fallback (`--profile local_16gb --url http://127.0.0.1:8190 --max-refs 4`):**
  - Models & parameters: `qwen-image-2.1-UC-Q6_K.gguf` + `qwen3vl_8b_int8_convrot.safetensors`, `resolution = 1024`, `steps = 24`, `--disable-dynamic-vram --reserve-vram 1.5`.
  - **Windows crash guards:** Never run Qwen-Image-2.1 Q6_K on a dynamic-VRAM / `--fast-disk` heavy worker (`:8191` — fails with `RuntimeError: aimdo memory compile error`). Because Windows `ComfyUI-GGUF` can hit an `unpatch_model` C++ access violation on UNet unload, recycle `:8190` cleanly between shots (`stdin=DEVNULL`, file-redirected logs, `DETACHED_PROCESS`, never `cmd /c ...cmd` piped into PowerShell). Pass `--max-refs 4` so 5+ reference slots auto-tile into one board (~4–5 s/it instead of ~15 s/it exceeding the 420 s timeout).
- **Optional cloud alternatives:** Subscription-backed `gflow-cli` (`gflow image`, Nano Banana 2.1, no API key — see [gflow-cli.md](gflow-cli.md)), official `gemini-api` CLI (`GEMINI_API_KEY`: Nano Banana 2), or manual desktop Chrome Google Flow (Nano Banana 2.1).
