---
name: windblown-letter-lines
description: 将用户上传的 1 张照片（风景、街拍、人像、旅拍或静物）离线渲染为 3:4 竖版「随风散开的字」动态短视频（720×960、30fps、4.80 秒 H.264 MP4）。底图叠加左下至右上的柔暗斜向氛围压暗，左下角排布贴合画面内容的两行暖橘色粗体短句，分别自 1.22 秒与 1.38 秒起逐字错峰起飞，沿右上微风曲线轻盈摆动、轻微透视翻转并柔缓淡出清场。适用于单图氛围感吹散文字短视频，不用于静态图文海报或多镜头混剪。
license: "MIT"
---

# 随风散开的字 · Windblown Letter Lines

**看图定焦点与两行文案 → 投放原图与完整 Skill 包 → 执行包内唯一固定脚本 → 私下验收 6 帧质检图 → 仅发布唯一最终 `.mp4`。**

本 Skill 100% 离线运行（仅依赖 Python 标准库、`Pillow`、`NumPy` 与本地 `ffmpeg`，零联网、零额外装包），将单张照片渲染为 720×960、30fps、4.80 秒的高清 H.264 `yuv420p` MP4 短视频（默认无声，支持传入本地授权 `bgm` 音频，不添加程序合成音效）。

---

## 执行流程

1. **确认素材与两行短句**：
   - 需要用户提供 1 张照片（JPG/PNG/WebP）；任意纵横比与构图均自动适配 3:4 满幅裁切，不要要求用户换图。仅安装 Skill 或缺少素材时不执行渲染。
   - 观察画面左下角与主体分布：默认起点 `text_origin: [0.08, 0.705]` 位于画面左下舒适读字区；若左下角恰好是重要人脸，可适度微调 `focus` 或将 `text_origin` 移至低干扰区域（如 `[0.08, 0.78]`）。
   - **看图定制两行氛围短句（必做，情绪意象优先，严禁照搬示例句或直白贴标签）**：若用户指定了文字，原样填入 `text: [行1, 行2]`；若用户只传照片未指定文案，**必须围绕照片的光影、风感、季节与留白心境现场拟定 2 行杂志/电影感英文或中文短句**（每行约 8～16 字符或 4～8 汉字，如城市窗景 `["AFTER THE RAIN", "STILL IN LIGHT."]`、海边日落 `["LET THE WIND", "CARRY IT AWAY."]`、暮色人像 `["QUIET HOURS", "FADING SOFTLY."]`、秋日散步 `["LATE AUTUMN", "WARM DRIFT."]`），**严禁套用 `HAPPINESS IS SO SIMPLE.` 或直白物体标签**。完整参数见[参数与字段说明](references/params.md)。

2. **投放素材与完整 Skill 包**：
   - 通过宿主文件投放能力，将用户照片与本 Skill 完整目录（含 `scripts/render.py` 与 `assets/fonts/`）投放到沙箱工作区，取得真实相对路径。
   - 严禁传入素材代号、远端 URL、外部绝对路径或 `..` 路径。

3. **执行唯一固定渲染命令**：
   - 在工作区根目录（工作目录 `.`）执行唯一固定命令，仅替换相对路径与 JSON 参数：

```text
python3 '<包相对路径>/scripts/render.py' --out '<工作区内本次输出目录>' --config-json '<本次任务的 JSON 对象>'
```

   - **单引号转义规则**：Bash 外层使用单引号包裹路径和 JSON，JSON 内部统一双引号；若文案含英文撇号 `'`（如 `DON'T`），在 Shell 层必须写成 `'\''`（严禁写成 `\'`）。
   - **硬性执行边界**：
     - 严禁端内现场编写或修改 Python/Shell/HTML 代码、另写临时 `.json` 文件、运行 `pip install`、联网下载字体或额外调用 `ffmpeg` 转码。
     - 本 Skill 只交付唯一 `.mp4` 视频，严禁交付交互 HTML 页面或网页卡片。

4. **按 stdout JSON 状态推进与私下视觉质检**：
   - 脚本退出码 `0` 时，`stdout` 输出单个 JSON，包含 `artifact.relative_path`（最终 MP4）与 `qa.keyframes_relative_path`（`work/qa_keyframes.png` 6 帧 2×3 联系表）。
   - **私下质检与发布严格隔离**：先用宿主文件查看能力**仅私下读取** `qa.keyframes_relative_path` 核验画面，切勿在质检阶段发布该联系表。
   - **视觉验收门槛**：
     - 前 1.2 秒两行暖橘色粗体文字（`#f2a35f`）稳妥停驻左下角、带柔和暗影，斜向压暗使字迹在亮/暗照片上均清晰可读、无越界截断、无缺字方块；
     - 1.22 秒起第一行、1.38 秒起第二行按字符顺序错峰起飞，沿右上曲线自然散开、带轻盈正弦摆动与柔缓翻转；
     - 末段（约 4.5–4.8 秒）字符柔缓淡出，画面自然清场收尾。
   - 若起点遮挡关键人脸或构图欠佳，全任务最多进行 **1 次**有明确依据的 JSON 修正（微调 `focus`、`text_origin` 或 `text_color`）并重跑同一命令，重新私下验收。

5. **仅发布唯一最终 `.mp4` 并收尾**：
   - 验收通过后，通过宿主媒体发布通道**仅发布唯一最终**的 `.mp4` 视频成片（`artifact.relative_path`）。
   - 若宿主工具将**读取列表与发布列表分开**，将最终 `.mp4` 相对路径同时原样填入两者，**严禁**将 `work/qa_keyframes.png` 或其他 `work/` 内部文件混入发布列表。
   - 确认发布成功后用简洁自然的中文简短收尾，绝不暴露沙箱路径、错误码、内部工具名或脚本文件名。

---

## 常用配置示例

```text
# 1. 街景照片：按画面内容定制两行英文短句（无声）
python3 '<包相对路径>/scripts/render.py' --out 'outputs/windblown' --config-json '{"source": "inputs/city.jpg", "text": ["CITY LIGHTS", "NEVER SLEEP."]}'

# 2. 自定义含撇号英文/中文双行
python3 '<包相对路径>/scripts/render.py' --out 'outputs/windblown' --config-json '{"source": "inputs/photo.jpg", "text": ["DON'\''T LOOK BACK", "微风正好。"]}'
```

---

## 随包资源

- `scripts/render.py`：离线斜向氛围压暗、逐字微风曲线翻转物理动画与 `ffmpeg` 编码脚本。
- `references/params.md`：完整 JSON 字段定义、起飞时序参数与错误码指南。
- `assets/fonts/Oswald-Bold.ttf`：窄高粗体拉丁大写主字体（还原参考原片修长粗体字形）。
- `assets/fonts/NotoSansSC-Bold.ttf`：简体中文离线兜底字体。
- `assets/fonts/OFL.txt`：随包字体 SIL Open Font License 授权文本。

---

## 常见场景调优

- **左下角存在重要人脸或核心物体**：优先微调 `focus` 或将 `text_origin` 下移/微调至低干扰留白区，避免静止阶段文字遮挡五官。
- **中英混排或长短句**：脚本按完整字符前缀精确排版，超宽自动等比缩字不溢出右边距；包含空格时仍保持原版逐字错峰起飞节奏。
- **高对比自动字色**：`text_color` 默认 `"auto"`，会依据左下区域局部底色自动挑选高对比撞色（暗/冷底优先暖橘或冰青，亮底自动切深墨色），也支持传入指定 HEX。

---

## 停止准则

- 修正达到 1 次上限后仍不满足视觉验收，或环境缺少 `ffmpeg`、媒体发布受阻时立即停止并如实回复用户，**绝不发布缺陷视频**。
