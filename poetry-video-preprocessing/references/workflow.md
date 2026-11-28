# 工作文件和命令

`P` 表示制作技能 `poetry-video-production` 所在目录，`K` 表示本技能目录，`E` 表示单集工作区。下例均从终端运行，把字母替换为对应路径。脚本会自动寻找同仓库的制作技能，或者同级安装的制作技能。自定义布局可在任一子命令末尾加 `--production <P>`。需要 Python 3.10+，生成对照页时使用 Pillow。

## 查重回执

```text
python <K>/scripts/preprocess.py dedup <E> --author "作者" --title "完整题名"
```

制作端通过 `POETRY_VIDEO_DELIVERY_ROOT` 或 `POETRY_VIDEO_REVIEW_DIR`、`POETRY_VIDEO_PUBLISH_DIR`、`POETRY_VIDEO_ARCHIVE_DIR` 定位其真实队列。把同一频道的单集工作区放在共同的预处理目录下。程序读取 `E` 的同级单集 `qa/preprocess/dedup.json`，并在这个共同目录使用短时文件锁，使同时发起的同题查重按顺序登记。继续同一路径下的本集时会排除自身。

`duplicate` 会列出来源。遇到 `needs_comparison`，核对同词牌作品的副题、首句或全文后，可用同一命令加 `--distinction "两篇首句分别是……，对应……"` 留下确认依据。此参数仅处理同词牌警示。实际匹配、目录不可访问或索引缺失都会保留在回执里。

## 分镜输入

确认选题后在 `E/preprocess.json` 指定节目采用的**实际**文件。示意如下。

```json
{
  "author": "作者",
  "title": "完整题名",
  "size": [1920, 1080],
  "keyframes_spec": "keyframes_spec.json",
  "editions": {
    "recitation": {
      "manifest": "cuts/recitation.json",
      "voice_plan": "script/recitation.json"
    },
    "appreciation": {
      "manifest": "cuts/appreciation.json",
      "voice_plan": "script/appreciation.json"
    }
  }
}
```

- `voice_plan` 是制作技能原有的文字分段格式。读取 `jobs[0].segments[]` 里的 `beat`、`role` 和原稿 `text`。同一节拍可以有多句，预处理阶段无需生成音频。有现成制作清单时，也可以省略 `voice_plan`，直接读取该清单中的 `voice_plan_json`。
- 编辑清单只需可用于前期的 `shots` 字段，稍后可补齐成片字段。举例，两版都以 `{"keyframe":"verse_wide","beat":1}` 开始；赏析版在其后可以有 `{"keyframe":"visitor_waiting","beat":2}`、`{"keyframe":"detail_revealed","beat":2}`；结尾用 `{"keyframe":"closing","span":"finale"}`。完整原诗的文本应与两版讲稿逐行核实。讲解镜头要能解释对应段落的新信息。
- `keyframes_spec` 使用制作技能的关键帧规格，每个可播放镜号都有 `key` 和 `scene`；动作写在 `action`，起止姿态写在 `entry_state` 和 `exit_state`。规格中仅用来取景的母图可声明 `"reference_only":true`，定妆等沿用 `"continuity":false`。明确设计成完全静止的首尾画面可写 `hold_reason`，并说明镜头功能。参考图和场记用法见制作技能的 `references/continuity-bible.md`、`references/art-bible.md`。
- `preprocess.json` 引用的文件均相对 `E`。编辑清单自带的 `voice_plan_json` 相对该清单。场记里的角色、物件参考和可选 `master_image` 相对场记文件。场景母图也是播放镜头时默认取该镜的首帧；纯参考母图默认读取关键帧规格 `out_dir/<master>.jpg`，也可以用 `master_image` 指向已批准的 PNG。
- 程序会按两版**分别**检查镜序和动作连续性。每个讲解节拍都要有镜号，每个可播放镜号都要出现在至少一版。跨版共用镜只计一对。标题、图卡文字可后期叠加，有独立底图的过渡或全诗收束镜仍须入表。

```text
python <K>/scripts/preprocess.py plan <E>
python <P>/scripts/check_consistency.py footwear <本次提交的完整正向视觉提示词.txt>
```

## 审核与交付

把在线生成后验收用的图片放在 `E/frames/<key>/first.png` 和 `last.png`。尺寸默认 1920×1080，也可在 `size` 指定其他统一的 16:9 尺寸。保留引擎原图，规格化交付图时等比例处理。

```text
python <K>/scripts/preprocess.py review <E>
python <K>/scripts/preprocess.py verify <E>
```

先运行 `review`，打开 `qa/preprocess/review.json` 的 `boards` 中列出的所有页。镜内行显示首帧和尾帧，切镜行显示上一镜尾帧与下一镜首帧。每一行的 `context` 对应原稿和场景。目视检查后填 `result` 为 `pass` 或 `fail`，在 `observation` 记下可见事实或需要重做的位置。例如“入镜时右手贴在门板；下一镜换成侧脸近景，指节仍贴在同一扇门上”。打开原图核对远景小人、鞋底及人脸细节；遇到人物状态在空镜后重现，连同上一次看见该人物的原图一起看。

修图或改镜序后再次运行 `review`。程序保留仍匹配的已审记录，改动涉及的行回到 `pending`。全部行目视通过后再运行 `verify`。成功会生成 `qa/preprocess/handoff.json`，含两版镜序、镜内与切镜的审核数量、文件尺寸和 SHA-256。只有当次验证通过的交接包标记为完成。

进入后续制作时，引用这份交接单的镜号。现有 `gen_ltx2_i2v.py` 可用 `--image <E>/frames/<key>/first.png --continuity-spec <spec> --shot <key>` 接收已审首帧。镜头动作提示覆盖场记的终点，生成后从实际视频取最后一个可用帧，与 `last.png` 对照。支持双端图像控制的引擎可把两张图分别接到首帧和尾帧输入。
