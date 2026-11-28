# 3D、AI 与座舱设计早报

每日一期的中文晨间简报，整理 3D 图形、AI 工具与智能座舱设计方向的公开资讯。纯静态站点，托管在 GitHub Pages：

**https://wkx0819-spec.github.io/morning-brief/**

同事每天打开同一个固定链接（公司 IM 机器人推送），首页永远是最新一期；我们只更新内容，不改链接。

站点完全自包含：不引用任何外部 CDN、字体、脚本、统计或网络图片，在国内网络下可以正常打开。字体全部使用系统字体（苹方、冬青黑体、思源黑体、微软雅黑；标题用宋体）。

## 目录结构

```
briefs/YYYY-MM-DD.md     每日内容（唯一需要手写的文件）
build.py                 生成脚本，仅用 Python 3 标准库
assets/style.css         全站样式
index.html               【生成】最新一期
archive/YYYY-MM-DD.html  【生成】每一天的归档页
archive/index.html       【生成】往期列表（新的在前，最新一期有标记）
.nojekyll                让 GitHub Pages 直接发布静态文件
```

标【生成】的文件不要手动编辑，每次运行 `build.py` 都会覆盖。

## 每日更新步骤

1. 新建 `briefs/YYYY-MM-DD.md`（例如 `briefs/2026-11-29.md`），按下方格式填写。
2. 在仓库根目录运行：

   ```bash
   python3 build.py
   ```

   成功时会打印最新一期日期和写入的文件；格式有误时会列出「文件名:行号: 问题」并以非 0 退出，**此时不会生成任何 HTML**，修正后重新运行即可。
3. 提交并推送到 `main` 分支：

   ```bash
   git add briefs index.html archive
   git commit -m "早报 2026-11-29"
   git push origin main
   ```

推送后 GitHub Pages 通常在一两分钟内更新。除了新增一个 Markdown 文件，不需要任何手动修改 HTML 的步骤。

如果删除了某天的 `briefs/*.md`，重新构建时会同时删除对应的 `archive/YYYY-MM-DD.html`。

## Markdown 格式（严格）

脚本不依赖任何 Markdown 库，只认下面这几条规则：

| 规则 | 说明 |
| --- | --- |
| 文件名 | `briefs/YYYY-MM-DD.md`，日期必须有效。以 `_` 开头的文件会被忽略，可用作草稿。 |
| 第 1 个非空行 | 固定为 `# 3D、AI 与座舱设计早报` |
| 第 2 个非空行 | `日期：YYYY-MM-DD`，必须与文件名一致（中文冒号或英文冒号均可） |
| `## 栏目名` | 必须正好 3 个，按顺序且一字不差：<br>1. `3D、引擎与图形学`<br>2. `AI：热门推特与 GitHub`<br>3. `3D 座舱、软硬协同与多感官体验` |
| `### 标题` | 一条资讯的标题。每个栏目 **3–4 条**。 |
| 普通文字行 | 该条的正文，写在标题之后、链接之前。连续多行会合并成一段；空行分段。建议一段即可。 |
| `- https://…` | 来源链接，每行一个，至少 1 个，写在正文之后。只写网址本身，页面上会自动显示为域名（GitHub / X 会带上账号或仓库名）。 |

其他注意：

- 正文和标题按纯文本处理，不支持加粗、行内链接等 Markdown 语法；`<`、`&` 等字符会被自动转义，可以放心写。
- 不支持 `####` 及更深的标题。
- 链接在页面中以新标签页打开（`target="_blank" rel="noopener noreferrer"`）。

### 示例

```markdown
# 3D、AI 与座舱设计早报

日期：2026-11-29

## 3D、引擎与图形学

### 一句话标题
一段简短的中文说明，交代是什么、关键点和限制。

- https://example.com/article

### 第二条标题
正文。

- https://example.com/a
- https://example.com/b

### 第三条标题
正文。

- https://example.com/c

## AI：热门推特与 GitHub

### 标题
正文。

- https://github.com/owner/repo

（……共 3–4 条）

## 3D 座舱、软硬协同与多感官体验

### 标题
正文。

- https://example.com/d

（……共 3–4 条）
```

## 发布设置

- GitHub Pages 从 **`main` 分支根目录**（`/ (root)`）发布：仓库 Settings → Pages → Build and deployment → Source 选 “Deploy from a branch”，Branch 选 `main` / `/ (root)`。
- 公开地址：https://wkx0819-spec.github.io/morning-brief/
- 站内所有链接与样式均为相对路径，因此在 `/morning-brief/` 子路径下、在仓库根目录本地直接双击打开 `index.html` 都能正常显示。

## 本地预览

直接用浏览器打开 `index.html` 即可；或者：

```bash
python3 -m http.server 8000
# 访问 http://localhost:8000/
```
