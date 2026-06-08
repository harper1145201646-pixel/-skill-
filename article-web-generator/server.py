from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from app_core import generate_article_markdown, insert_images, markdown_to_html, slugify_topic


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
GENERATED_DIR = ROOT / "generated"
ILLUSTRATOR_SCRIPT = Path("/Users/harper/.codex/skills/article-image-illustrator/scripts/generate_article_images.py")
CURRENT_ARTICLE: dict[str, str] = {}


def load_env_file(path: Path) -> bool:
    if not path.exists():
        return False

    loaded = False
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded = True
    return loaded


def load_local_env() -> None:
    load_env_file(ROOT / ".env.local")
    load_env_file(ROOT / ".env")


def save_apimart_key(api_key: str, target: Path | None = None) -> None:
    clean_key = api_key.strip()
    if not clean_key:
        raise ValueError("APIMart key 不能为空")
    env_path = target or (ROOT / ".env.local")
    env_path.write_text(f'APIMART_API_KEY="{clean_key}"\n', encoding="utf-8")
    os.environ["APIMART_API_KEY"] = clean_key


def write_json(handler: SimpleHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def collect_generated_images(output_root: Path) -> list[str]:
    if not output_root.exists():
        return []
    folders = [path for path in output_root.iterdir() if path.is_dir()]
    if not folders:
        return []
    latest = max(folders, key=lambda path: path.stat().st_mtime)
    images = sorted(latest.glob("article-image-*.png")) + sorted(latest.glob("article-image-*.jpg"))
    if images:
        return [str(path) for path in images[:3]]

    result_file = latest / "apimart-result.json"
    if not result_file.exists():
        return []

    try:
        data = json.loads(result_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []

    urls: list[str] = []

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "url":
                    if isinstance(item, str):
                        urls.append(item)
                    elif isinstance(item, list):
                        urls.extend([url for url in item if isinstance(url, str)])
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(data)
    downloaded: list[str] = []
    for index, url in enumerate(urls[:3], start=1):
        target = latest / f"article-image-{index:02d}.jpg"
        try:
            request = urllib.request.Request(
                url,
                method="GET",
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/125 Safari/537.36",
                    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                },
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                target.write_bytes(response.read())
            downloaded.append(str(target))
        except Exception:
            continue
    return downloaded


def generate_images(markdown_path: Path, title: str, output_root: Path) -> tuple[list[str], str | None]:
    if not os.environ.get("APIMART_API_KEY"):
        return [], "未检测到 APIMART_API_KEY，已先生成无图文章。"
    if not ILLUSTRATOR_SCRIPT.exists():
        return [], f"未找到配图 skill 脚本：{ILLUSTRATOR_SCRIPT}"

    command = [
        sys.executable,
        str(ILLUSTRATOR_SCRIPT),
        "--article",
        str(markdown_path),
        "--out-dir",
        str(output_root),
        "--title",
        title,
        "--aspect-ratio",
        "16:9",
    ]
    try:
        subprocess.run(command, check=False, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return [], "配图生成超时，已保留无图文章。"

    images = collect_generated_images(output_root)
    if not images:
        return [], "配图任务未返回可下载图片，已保留无图文章。"
    return images, None


def public_image_path(path: str) -> str:
    return "/file/" + str(Path(path))


def image_paths_from_markdown(markdown: str) -> list[str]:
    return re.findall(r"^!\[[^\]]*\]\(([^)]+)\)", markdown, flags=re.MULTILINE)


def save_history_metadata(
    topic: str,
    article_dir: Path,
    images: list[str],
    generated_root: Path = GENERATED_DIR,
) -> None:
    article_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "topic": topic,
        "articleDir": str(article_dir),
        "draftPath": str(article_dir / "draft.md"),
        "previewPath": str(article_dir / "preview.html"),
        "images": images,
        "updatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (article_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


def infer_topic_from_article_dir(article_dir: Path) -> str:
    name = article_dir.name
    inferred = re.sub(r"^\d{8}-\d{6}-?", "", name)
    return inferred.replace("-", " ") or name


def list_history(generated_root: Path = GENERATED_DIR) -> list[dict]:
    if not generated_root.exists():
        return []
    items: list[dict] = []
    for article_dir in generated_root.iterdir():
        if not article_dir.is_dir():
            continue
        draft_path = article_dir / "draft.md"
        if not draft_path.exists():
            continue
        metadata_path = article_dir / "metadata.json"
        metadata: dict = {}
        if metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                metadata = {}
        items.append(
            {
                "topic": metadata.get("topic") or infer_topic_from_article_dir(article_dir),
                "articleDir": str(article_dir),
                "draftPath": str(draft_path),
                "previewPath": str(article_dir / "preview.html"),
                "updatedAt": metadata.get("updatedAt") or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(article_dir.stat().st_mtime)),
            }
        )
    return sorted(items, key=lambda item: item["updatedAt"], reverse=True)


def load_article_from_history(article_dir_value: str, generated_root: Path = GENERATED_DIR) -> dict:
    article_dir = Path(article_dir_value)
    resolved_root = generated_root.resolve()
    resolved_dir = article_dir.resolve()
    if resolved_root not in resolved_dir.parents and resolved_dir != resolved_root:
        raise ValueError("历史文章路径不在生成目录内。")
    draft_path = article_dir / "draft.md"
    if not draft_path.exists():
        raise ValueError("历史文章不存在或缺少 draft.md。")
    metadata_path = article_dir / "metadata.json"
    metadata = {}
    if metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            metadata = {}
    topic = metadata.get("topic") or infer_topic_from_article_dir(article_dir)
    markdown = draft_path.read_text(encoding="utf-8")
    images = image_paths_from_markdown(markdown)
    return rebuild_response_from_markdown(topic, article_dir, markdown, images, None)


def rebuild_response_from_markdown(
    topic: str,
    article_dir: Path,
    markdown: str,
    images: list[str],
    warning: str | None,
) -> dict:
    draft_path = article_dir / "draft.md"
    html_path = article_dir / "preview.html"
    draft_path.write_text(markdown, encoding="utf-8")
    html_body = markdown_to_html(markdown, image_src_rewriter=public_image_path)
    html_path.write_text(render_full_html(topic, html_body), encoding="utf-8")
    save_history_metadata(topic, article_dir, images)

    CURRENT_ARTICLE.clear()
    CURRENT_ARTICLE.update(
        {
            "topic": topic,
            "articleDir": str(article_dir),
            "draftPath": str(draft_path),
        }
    )

    return {
        "topic": topic,
        "markdown": markdown,
        "html": html_body,
        "articleDir": str(article_dir),
        "draftPath": str(draft_path),
        "previewPath": str(html_path),
        "images": [public_image_path(path) for path in images],
        "warning": warning,
    }


def build_article(topic: str) -> dict:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    slug = slugify_topic(topic)
    article_dir = GENERATED_DIR / f"{timestamp}-{slug}"
    article_dir.mkdir(parents=True, exist_ok=True)

    markdown = generate_article_markdown(topic)
    draft_path = article_dir / "draft.md"
    draft_path.write_text(markdown, encoding="utf-8")

    images_root = article_dir / "images"
    images, warning = generate_images(draft_path, topic, images_root)
    if images:
        markdown = insert_images(markdown, images)

    return rebuild_response_from_markdown(topic, article_dir, markdown, images, warning)


def current_article_or_error() -> tuple[str, Path, Path]:
    topic = CURRENT_ARTICLE.get("topic")
    article_dir = CURRENT_ARTICLE.get("articleDir")
    draft_path = CURRENT_ARTICLE.get("draftPath")
    if not topic or not article_dir or not draft_path:
        raise ValueError("还没有可重新生成的文章，请先生成一次。")
    return topic, Path(article_dir), Path(draft_path)


def regenerate_article_content() -> dict:
    topic, article_dir, draft_path = current_article_or_error()
    markdown = generate_article_markdown(topic)
    draft_path.write_text(markdown, encoding="utf-8")
    images_root = article_dir / "images-regenerated-content" / time.strftime("%Y%m%d-%H%M%S")
    images, warning = generate_images(draft_path, topic, images_root)
    if images:
        markdown = insert_images(markdown, images)
    return rebuild_response_from_markdown(topic, article_dir, markdown, images, warning)


def regenerate_images_only() -> dict:
    topic, article_dir, draft_path = current_article_or_error()
    markdown = draft_path.read_text(encoding="utf-8")
    markdown_without_images = re.sub(r"^!\[[^\]]*\]\([^)]+\)\n*", "", markdown, flags=re.MULTILINE)
    image_source_path = article_dir / "image-source.md"
    image_source_path.write_text(markdown_without_images, encoding="utf-8")
    images_root = article_dir / "images-regenerated" / time.strftime("%Y%m%d-%H%M%S")
    images, warning = generate_images(image_source_path, topic, images_root)
    if images:
        markdown = insert_images(markdown_without_images, images)
    else:
        markdown = markdown_without_images
    return rebuild_response_from_markdown(topic, article_dir, markdown, images, warning)


def render_full_html(title: str, html_body: str) -> str:
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <main class="article-preview exported">{html_body}</main>
</body>
</html>
"""


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            write_json(
                self,
                200,
                {
                    "hasApimartKey": bool(os.environ.get("APIMART_API_KEY")),
                    "illustratorScriptExists": ILLUSTRATOR_SCRIPT.exists(),
                },
            )
            return

        if parsed.path == "/api/history":
            write_json(self, 200, {"items": list_history()})
            return

        if parsed.path.startswith("/file/"):
            local_path = Path(unquote(parsed.path[len("/file/") :]))
            if not local_path.exists() or not local_path.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            suffix = local_path.suffix.lower()
            content_type = "image/jpeg" if suffix in {".jpg", ".jpeg"} else "image/png"
            if suffix == ".webp":
                content_type = "image/webp"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(local_path.stat().st_size))
            self.end_headers()
            shutil.copyfileobj(local_path.open("rb"), self.wfile)
            return

        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        if self.path not in {"/api/generate", "/api/regenerate-article", "/api/regenerate-images", "/api/history/load"}:
            write_json(self, 404, {"error": "Not found"})
            return
        try:
            if self.path == "/api/generate":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                topic = str(payload.get("topic", "")).strip()
                if not topic:
                    write_json(self, 400, {"error": "请输入文章主题"})
                    return
                result = build_article(topic)
            elif self.path == "/api/regenerate-article":
                result = regenerate_article_content()
            elif self.path == "/api/regenerate-images":
                result = regenerate_images_only()
            else:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                result = load_article_from_history(str(payload.get("articleDir", "")))
            write_json(self, 200, result)
        except Exception as exc:
            write_json(self, 500, {"error": str(exc)})


def main() -> None:
    load_local_env()
    os.chdir(STATIC_DIR)
    server = ThreadingHTTPServer(("127.0.0.1", 8787), Handler)
    print("Article generator running at http://127.0.0.1:8787", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
