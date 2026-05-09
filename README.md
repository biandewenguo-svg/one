# onework

一个面向抖音短视频剪辑的轻量命令行工具。它基于 `ffmpeg`，可以把横屏或任意比例素材快速处理成 1080x1920 竖屏视频，并叠加开头钩子文案、分段字幕、结尾引导语和背景音乐。

## 功能

- 自动缩放并裁切为抖音常用的 9:16 竖屏画布（1080x1920）。
- 支持按开始时间和时长截取素材。
- 支持整体变速。
- 支持顶部标题、底部 CTA，以及带时间轴的 CSV 字幕。
- 支持混入循环背景音乐，并分别控制原声和音乐音量。
- 支持 `--dry-run` 先预览将要执行的 `ffmpeg` 命令。

## 环境要求

- Python 3.10+
- `ffmpeg`（真正导出视频时需要；只预览命令可使用 `--dry-run`）

## 快速开始

```bash
python src/douyin_editor.py raw.mp4 douyin_edit.mp4 \
  --start 00:00:03 \
  --duration 18 \
  --title "3秒教你做出爆款封面" \
  --cta "关注我，下一条继续拆解" \
  --caption-file captions.csv \
  --music bgm.mp3
```

如果你想先检查命令而不导出视频：

```bash
python src/douyin_editor.py raw.mp4 douyin_edit.mp4 --title "爆款开头" --dry-run
```

## 字幕 CSV 格式

字幕文件必须包含 `start,end,text` 三列，时间可以写秒数，也可以写 `HH:MM:SS.mmm`。

```csv
start,end,text
0,2.5,先用一句话说清结果
2.5,5,再展示关键步骤
00:00:05,00:00:08,最后给出行动建议
```

## 常用参数

| 参数 | 说明 |
| --- | --- |
| `--start` | 截取开始时间，如 `3.5` 或 `00:00:03.5` |
| `--duration` | 输出时长，如 `15` |
| `--speed` | 变速倍数，如 `1.2` |
| `--title` | 顶部钩子文案 |
| `--cta` | 底部引导关注/评论文案 |
| `--caption-file` | 分段字幕 CSV |
| `--music` | 背景音乐文件 |
| `--original-volume` | 混音时原声音量，默认 `1.0` |
| `--music-volume` | 混音时音乐音量，默认 `0.18` |
| `--crf` | 视频质量，数值越低质量越高，默认 `20` |
| `--dry-run` | 只打印命令，不执行导出 |
