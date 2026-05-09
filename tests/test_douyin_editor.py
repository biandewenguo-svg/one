import argparse
import tempfile
import unittest
from pathlib import Path

from src.douyin_editor import (
    TimedCaption,
    build_ffmpeg_command,
    build_video_filters,
    escape_drawtext,
    parse_time,
    read_captions,
)


class DouyinEditorTest(unittest.TestCase):
    def test_parse_time_supports_seconds_and_clock_values(self):
        self.assertEqual(parse_time("7.5"), 7.5)
        self.assertEqual(parse_time("01:02:03.5"), 3723.5)

    def test_escape_drawtext_handles_special_characters(self):
        self.assertEqual(escape_drawtext("50%: it's ok"), r"50\%\: it\'s ok")

    def test_build_video_filters_contains_portrait_format_and_captions(self):
        filters = build_video_filters(
            speed=1.25,
            title="开头三秒抓人",
            cta="关注我，看下一集",
            captions=[TimedCaption(0, 2.5, "第一句字幕")],
        )
        self.assertIn("scale=1080:1920", filters)
        self.assertIn("crop=1080:1920", filters)
        self.assertIn("setpts=PTS/1.25", filters)
        self.assertIn("between(t,0.000,2.500)", filters)
        self.assertIn("关注我，看下一集", filters)

    def test_read_captions_loads_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "captions.csv"
            path.write_text("start,end,text\n0,1,你好\n00:00:02,00:00:03,第二句\n", encoding="utf-8")
            captions = read_captions(path)
        self.assertEqual(captions, [TimedCaption(0.0, 1.0, "你好"), TimedCaption(2.0, 3.0, "第二句")])

    def test_build_ffmpeg_command_with_music_maps_mixed_audio(self):
        args = argparse.Namespace(
            input=Path("input.mp4"),
            output=Path("out.mp4"),
            start="1",
            duration="12",
            speed=1.0,
            title="爆款开头",
            cta=None,
            caption_file=None,
            music=Path("bgm.mp3"),
            original_volume=0.9,
            music_volume=0.2,
            crf=20,
            preset="medium",
        )
        command = build_ffmpeg_command(args)
        self.assertIn("-stream_loop", command)
        self.assertIn("[voice][music]amix=inputs=2:duration=first:dropout_transition=2[aout]", " ".join(command))
        self.assertIn("[aout]", command)


if __name__ == "__main__":
    unittest.main()
