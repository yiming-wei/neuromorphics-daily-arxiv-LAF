import json
import runpy
import tempfile
import unittest
from contextlib import chdir
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import arxiv
import daily_arxiv

SCRIPT = Path(daily_arxiv.__file__).resolve()
TOPIC = next(iter(daily_arxiv.TOPICS))


class Paper:
    def __init__(self, paper_id, title):
        self.paper_id = paper_id
        self.title = title
        self.entry_id = f"https://arxiv.org/abs/{paper_id}"
        self.authors = ["Ada Example"]
        self.updated = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def get_short_id(self):
        return self.paper_id


class RefreshTests(unittest.TestCase):
    def test_collection_without_external_code_lookup(self):
        with patch.object(arxiv.Client, "results", return_value=iter([
            Paper("2612.00001v2", "A | B"),
            Paper("physics/0612345v3", "Legacy arXiv identifier"),
        ])) as fetch:
            data, _ = daily_arxiv.get_daily_papers(TOPIC, '"spintronics"', 100)
        self.assertEqual(fetch.call_args.args[0].max_results, 100)
        self.assertEqual(set(data[TOPIC]), {"2612.00001", "physics/0612345"})
        row = data[TOPIC]["2612.00001"]
        self.assertIn("A &#124; B", row)
        self.assertIn("2612.00001v2", row)
        self.assertTrue(row.endswith("|null|\n"))

    def test_entrypoint_updates_readme_and_json_without_losing_old_links(self):
        old_row = "|Old title|**[link](https://github.com/example/code)**|\n"
        archived = "|Older archived row|null|\n"
        with tempfile.TemporaryDirectory() as work, chdir(work):
            Path("neuromorphic-arxiv-daily.json").write_text(json.dumps({
                TOPIC: {"2612.00001": old_row, "2411.00001": archived},
            }))
            with patch.object(arxiv.Client, "results", side_effect=lambda search: iter([
                Paper("2612.00001v2", "Revised paper"),
                Paper("2612.00002v1", "New paper"),
            ])) as fetch:
                runpy.run_path(str(SCRIPT), run_name="__main__")
            self.assertEqual(fetch.call_count, len(daily_arxiv.TOPICS))
            data = json.loads(Path("neuromorphic-arxiv-daily.json").read_text())
            self.assertEqual(data[TOPIC]["2411.00001"], archived)
            self.assertIn("https://github.com/example/code", data[TOPIC]["2612.00001"])
            self.assertTrue(data[TOPIC]["2612.00002"].endswith("|null|\n"))
            readme = Path("README.md").read_text()
            self.assertIn("New paper", readme)
            self.assertIn("Updated on", readme)

    def test_empty_or_failed_response_leaves_archive_unchanged(self):
        for returns in ([], RuntimeError("arXiv unavailable")):
            with self.subTest(returns=returns), tempfile.TemporaryDirectory() as work, chdir(work):
                archive = Path("neuromorphic-arxiv-daily.json")
                readme = Path("README.md")
                archive.write_text("{}")
                readme.write_text("Old README")
                mocked = (patch.object(arxiv.Client, "results", side_effect=returns)
                          if isinstance(returns, Exception)
                          else patch.object(arxiv.Client, "results", return_value=iter(returns)))
                with mocked, self.assertRaises(RuntimeError):
                    runpy.run_path(str(SCRIPT), run_name="__main__")
                self.assertEqual(archive.read_text(), "{}")
                self.assertEqual(readme.read_text(), "Old README")


if __name__ == "__main__":
    unittest.main()
