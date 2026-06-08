import unittest

from app_core import generate_article_markdown, insert_images, markdown_to_html


class ArticleCoreTests(unittest.TestCase):
    def test_generate_article_markdown_uses_topic_and_sections(self):
        markdown = generate_article_markdown("AI 产品经理求职")

        self.assertIn("# AI 产品经理求职", markdown)
        self.assertIn("## 一、选题判断", markdown)
        self.assertIn("## 二、背景变化", markdown)
        self.assertIn("## 三、读者痛点", markdown)
        self.assertIn("## 六、行动清单", markdown)
        self.assertIn("## 七、结尾", markdown)

    def test_generate_article_markdown_creates_deeper_3500_word_draft(self):
        markdown = generate_article_markdown("AI 产品经理求职")

        self.assertGreaterEqual(len(markdown), 3500)
        self.assertLessEqual(len(markdown), 4600)
        self.assertIn("反面提醒", markdown)
        self.assertIn("判断标准", markdown)
        self.assertIn("可执行", markdown)

    def test_insert_images_places_cover_after_title_and_inline_after_sections(self):
        markdown = "# 标题\n\n导语\n\n## 第一节\n\n正文\n\n## 第二节\n\n正文"
        images = ["/tmp/cover.jpg", "/tmp/one.jpg", "/tmp/two.jpg"]

        result = insert_images(markdown, images)

        self.assertIn("# 标题\n\n![封面图](/tmp/cover.jpg)\n\n导语", result)
        self.assertIn("## 第一节\n\n![章节配图 1](/tmp/one.jpg)\n\n正文", result)
        self.assertIn("## 第二节\n\n![章节配图 2](/tmp/two.jpg)\n\n正文", result)

    def test_markdown_to_html_renders_basic_article_elements(self):
        markdown = "# 标题\n\n![封面](/tmp/a.jpg)\n\n## 小节\n\n- 要点"

        html = markdown_to_html(markdown)

        self.assertIn("<h1>标题</h1>", html)
        self.assertIn('<img src="/tmp/a.jpg" alt="封面">', html)
        self.assertIn("<h2>小节</h2>", html)
        self.assertIn("<li>要点</li>", html)

    def test_markdown_to_html_can_rewrite_image_sources_for_browser_access(self):
        markdown = "![封面](/Users/me/demo.jpg)"

        html = markdown_to_html(markdown, image_src_rewriter=lambda src: f"/file/{src}")

        self.assertIn('<img src="/file//Users/me/demo.jpg" alt="封面">', html)


if __name__ == "__main__":
    unittest.main()
