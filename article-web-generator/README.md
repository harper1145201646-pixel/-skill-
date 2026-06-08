# Web 文章生成器

一个本地运行的图文草稿生成器：

1. 在对话框输入文章主题。
2. 自动生成 Markdown 文章文案。
3. 调用 `article-image-illustrator` skill 生成 3 张配图。
4. 自动把图片插入文章。
5. 在浏览器里即时预览最终图文草稿。

## 启动

```bash
python3 server.py
```

打开：

```text
http://127.0.0.1:8787
```

## 配图

配图依赖 APIMart key：

```bash
export APIMART_API_KEY="你的 key"
```

如果没有 key，工具仍会生成文章和预览，只是不会生成配图。

## 输出目录

生成结果保存在：

```text
article-web-generator/generated/
```

每次生成会创建一个时间戳目录，里面包含：

- `draft.md`
- `preview.html`
- `images/`

## 测试

```bash
python3 -m unittest discover -s tests
```
