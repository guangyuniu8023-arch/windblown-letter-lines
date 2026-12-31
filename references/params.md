# 参数与字段说明 · windblown-letter-lines

## 固定输出规格

- **画幅与分辨率**：`720 × 960`（3:4 竖屏）
- **帧率与时长**：`30 fps`，共 `144` 帧，`4.80` 秒
- **逐字错峰起飞时序**：
  - `0.00–1.22s`：两行文字静止停驻于左下角
  - 第一行起飞：`t_start = 1.22 + 1.93 × j`（`j` 为含空格在内的归一化字序）
  - 第二行起飞：`t_start = 1.38 + 1.85 × j`
  - 单字飞行历时约 `1.12–1.62s`，末 `1/7` 行程线性柔缓淡出，尾段自然清场
- **视频编码**：H.264（`libx264`）、`yuv420p`、`+faststart`、默认 `crf=18`
- **默认音频**：无声（`audio_mode: "mute"`）；可选 `"synth"` 或本地配乐
- **质检产物**：`<out>/work/qa_keyframes.png`（6 帧 2×3 联系表，仅内部质检，严禁对外发布）

## JSON 配置字段

| 字段 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `source` | `string` | 必填 | 用户照片沙箱相对路径（兼容别名 `photo` / `image` / `photos[0]`） |
| `text` | `string[2]` | `["HAPPINESS IS", "SO SIMPLE."]` | 左下角两行短句（兼容别名 `lines`）；默认纯英文（仅用户明确要求时支持中文兜底） |
| `uppercase` | `boolean` | `true` | 拉丁字母是否自动转为大写 |
| `focus` | `[number, number]` | `[0.5, 0.5]` | 满幅 3:4 裁切焦点归一化坐标 `[fx, fy]` |
| `text_origin` | `[number, number]` | `[0.08, 0.705]` | 第一行文字左基线归一化起点 `[x, y]` |
| `text_color` | `string` | `"#f2a35f"` | 暖橘色文字 HEX 色值 |
| `wash_strength` | `number` | `1.0` | 左下至右上斜向深色氛围压暗强度（0.0–1.5，1.0 对应 34%→3%） |
| `stagger` | `number` | `1.0` | 逐字起飞间隔倍率（0.5–1.4） |
| `speed` | `number` | `1.0` | 整体动画节奏倍率（0.5–2.0） |
| `seed` | `integer` | `17` | 确定性风场随机种子（控制摆幅、轨迹与翻转角度） |
| `audio_mode` | `string` | `"mute"` | `"mute"`（无声）或 `"synth"`（离线合成柔和微风和弦音轨） |
| `bgm` | `string` | 无 | 可选本地音频相对路径 |
| `crf` | `integer` | `18` | H.264 压缩质量（14–28） |

## stdout 返回结构

```json
{
  "status": "success",
  "artifact": {
    "relative_path": "outputs/windblown/final.mp4",
    "format": "mp4",
    "width": 720,
    "height": 960,
    "fps": 30,
    "duration": 4.8,
    "audio": "mute"
  },
  "qa": {
    "keyframes_relative_path": "outputs/windblown/work/qa_keyframes.png"
  },
  "checks": {
    "glyph_coverage": "ok",
    "external_network_urls": 0
  },
  "visual_review": "not_performed"
}
```

## 常见错误码与处置

- `INVALID_CONFIG`：检查 `--config-json` 是否为完整合法 JSON，以及 Shell 单引号内的英文撇号是否写成 `'\''`。
- `SOURCE_NOT_FOUND` / `INVALID_IMAGE`：核对照片相对路径是否存在且可读。
- `MISSING_FFMPEG` / `FFMPEG_FAILED`：沙箱缺少 `ffmpeg` 时立即停止并如实告知用户。
