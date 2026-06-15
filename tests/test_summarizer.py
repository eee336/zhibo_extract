import json
import tempfile
import unittest
from pathlib import Path

from zhibo_extract.summarizer import summarize_session


class SummarizerTest(unittest.TestCase):
    def test_extractive_summary_writes_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp)
            events = [
                {"ts": "2026-06-15T13:20:00+08:00", "type": "live_start", "anchor": "测试主播"},
                {"ts": "2026-06-15T13:21:00+08:00", "type": "snapshot", "new_lines": ["今天讲新品上架"]},
                {"ts": "2026-06-15T13:30:00+08:00", "type": "live_end", "anchor": "测试主播"},
            ]
            (session / "events.jsonl").write_text(
                "\n".join(json.dumps(event, ensure_ascii=False) for event in events) + "\n",
                encoding="utf-8",
            )

            out = summarize_session(
                session,
                {
                    "summary": {
                        "provider": "extractive",
                        "max_input_chars": 10000,
                    }
                },
            )

            text = out.read_text(encoding="utf-8")
            self.assertIn("# 直播总结", text)
            self.assertIn("今天讲新品上架", text)


if __name__ == "__main__":
    unittest.main()

