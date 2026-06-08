const topicInput = document.querySelector("#topic");
const generateBtn = document.querySelector("#generateBtn");
const statusEl = document.querySelector("#status");
const previewEl = document.querySelector("#preview");
const previewTitle = document.querySelector("#previewTitle");
const markdownOutput = document.querySelector("#markdownOutput");
const draftPath = document.querySelector("#draftPath");
const previewPath = document.querySelector("#previewPath");
const imageCount = document.querySelector("#imageCount");
const copyBtn = document.querySelector("#copyBtn");
const bunnyLoader = document.querySelector("#bunnyLoader");
const regenArticleBtn = document.querySelector("#regenArticleBtn");
const regenImagesBtn = document.querySelector("#regenImagesBtn");
const historyList = document.querySelector("#historyList");
const refreshHistoryBtn = document.querySelector("#refreshHistoryBtn");

let currentPreviewPath = "";
let currentMarkdown = "";

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
}

function setLoading(isLoading) {
  generateBtn.disabled = isLoading;
  regenArticleBtn.disabled = isLoading || !currentMarkdown;
  regenImagesBtn.disabled = isLoading || !currentMarkdown;
  generateBtn.textContent = isLoading ? "生成中，请稍候..." : "生成文章并自动配图";
  bunnyLoader.hidden = !isLoading;
}

function applyResult(data) {
  previewTitle.textContent = data.topic;
  previewEl.classList.remove("empty");
  previewEl.innerHTML = data.html;
  markdownOutput.textContent = data.markdown;
  currentMarkdown = data.markdown;
  currentPreviewPath = data.previewPath;

  draftPath.textContent = data.draftPath;
  previewPath.textContent = data.previewPath;
  imageCount.textContent = `${data.images.length} 张`;
  copyBtn.disabled = false;
  regenArticleBtn.disabled = false;
  regenImagesBtn.disabled = false;
  loadHistory();
}

async function postJson(url, payload = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "生成失败");
  }
  return data;
}

function renderHistory(items) {
  if (!items.length) {
    historyList.innerHTML = '<p class="history-empty">暂无历史记录</p>';
    return;
  }

  historyList.innerHTML = items.map((item) => `
    <button class="history-item" data-article-dir="${encodeURIComponent(item.articleDir)}">
      <span>${item.topic}</span>
      <small>${item.updatedAt}</small>
    </button>
  `).join("");
}

async function loadHistory() {
  try {
    const response = await fetch("/api/history");
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "读取历史失败");
    }
    renderHistory(data.items || []);
  } catch (error) {
    historyList.innerHTML = `<p class="history-empty">${error.message}</p>`;
  }
}

async function loadHistoryItem(articleDir) {
  setLoading(true);
  setStatus("正在加载历史文章...");
  try {
    const data = await postJson("/api/history/load", { articleDir });
    applyResult(data);
    topicInput.value = data.topic;
    setStatus("历史文章已加载，可以继续重新生成文章或图片。");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function generateArticle() {
  const topic = topicInput.value.trim();
  if (!topic) {
    setStatus("请先输入文章主题", true);
    topicInput.focus();
    return;
  }

  setLoading(true);
  setStatus("正在生成文章文案，并调用配图 skill。首次生成可能需要 1-2 分钟。");

  try {
    const data = await postJson("/api/generate", { topic });
    applyResult(data);

    setStatus(data.warning ? `已生成文章。${data.warning}` : "已生成图文草稿，并完成即时预览。");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function regenerateArticle() {
  setLoading(true);
  setStatus("正在重新生成文章内容，并重新匹配配图...");
  try {
    const data = await postJson("/api/regenerate-article");
    applyResult(data);
    setStatus(data.warning ? `已重新生成文章。${data.warning}` : "文章内容和配图已重新生成。");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function regenerateImages() {
  setLoading(true);
  setStatus("正在保留当前文章内容，并重新生成图片...");
  try {
    const data = await postJson("/api/regenerate-images");
    applyResult(data);
    setStatus(data.warning ? `已尝试重新生成图片。${data.warning}` : "图片已重新生成并插入文章。");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (!data.hasApimartKey) {
      setStatus("当前服务未检测到配图 API：可以生成文章，但不会自动配图。请先在后台配置本地 .env.local 并重启服务。", true);
      return;
    }
    if (!data.illustratorScriptExists) {
      setStatus("未找到文章配图 skill 脚本：可以生成文章，但不会自动配图。", true);
      return;
    }
    setStatus("配图 API 已就绪，可以生成图文草稿。");
  } catch (error) {
    setStatus("无法读取服务健康状态，请确认本地服务正在运行。", true);
  }
}

async function copyMarkdown() {
  if (!currentMarkdown) return;
  await navigator.clipboard.writeText(currentMarkdown);
  setStatus("Markdown 已复制到剪贴板。");
}

generateBtn.addEventListener("click", generateArticle);
regenArticleBtn.addEventListener("click", regenerateArticle);
regenImagesBtn.addEventListener("click", regenerateImages);
copyBtn.addEventListener("click", copyMarkdown);
refreshHistoryBtn.addEventListener("click", loadHistory);
historyList.addEventListener("click", (event) => {
  const item = event.target.closest(".history-item");
  if (!item) return;
  loadHistoryItem(decodeURIComponent(item.dataset.articleDir));
});

topicInput.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
    generateArticle();
  }
});

checkHealth();
loadHistory();
