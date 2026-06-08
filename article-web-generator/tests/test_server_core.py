import tempfile
import unittest
from pathlib import Path

import server


class ServerCoreTests(unittest.TestCase):
    def test_rebuild_response_from_markdown_writes_preview_with_browser_image_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            article_dir = Path(tmp)
            image = article_dir / "image.jpg"
            image.write_bytes(b"jpg")
            markdown = f"# 标题\n\n![封面]({image})\n\n正文"

            result = server.rebuild_response_from_markdown("标题", article_dir, markdown, [str(image)], None)

            self.assertEqual(result["draftPath"], str(article_dir / "draft.md"))
            self.assertIn("/file/", result["html"])
            self.assertIn(str(image), (article_dir / "draft.md").read_text(encoding="utf-8"))
            self.assertIn("/file/", (article_dir / "preview.html").read_text(encoding="utf-8"))

    def test_history_metadata_can_be_saved_listed_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            generated = Path(tmp) / "generated"
            article_dir = generated / "20260608-120000-demo"
            article_dir.mkdir(parents=True)
            markdown = "# Demo\n\n正文"
            (article_dir / "draft.md").write_text(markdown, encoding="utf-8")
            server.save_history_metadata("Demo", article_dir, [], generated_root=generated)

            history = server.list_history(generated)
            loaded = server.load_article_from_history(str(article_dir), generated_root=generated)

            self.assertEqual(history[0]["topic"], "Demo")
            self.assertEqual(history[0]["articleDir"], str(article_dir))
            self.assertEqual(loaded["topic"], "Demo")
            self.assertIn("<h1>Demo</h1>", loaded["html"])


if __name__ == "__main__":
    unittest.main()
