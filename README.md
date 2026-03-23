# web-analyzer-mcp

A local MCP (Model Context Protocol) server that gives Claude the ability to **analyze websites** — HTML structure, SEO metadata, and visual screenshots.

Built with Python. Works with Claude Code and Claude Desktop.

## Tools

### `analyze_html(url)`
Fetches a page and performs a structural HTML audit:
- **Heading hierarchy** (H1–H6) — checks for logical nesting and skipped levels
- **Image alt attributes** — finds missing or empty `alt` tags
- **Link quality** — detects empty `href`, `javascript:void`, hash-only anchors
- **Form accessibility** — checks for missing `<label>` associations and `action` attributes
- **DOM overview** — semantic elements usage, inline styles count, viewport/charset/lang

### `validate_seo(url)`
Checks all critical SEO metadata:
- **Title** tag — presence and length (30–60 chars)
- **Meta description** — presence and length (70–160 chars)
- **Canonical URL**
- **Open Graph** tags (og:title, og:description, og:image, og:url, og:type)
- **Twitter Cards** (twitter:card, twitter:title, twitter:description, twitter:image)
- **Schema.org / JSON-LD** structured data
- **H1** — exactly one per page
- **Robots** meta tag

### `screenshot_page(url, full_page?)`
Takes a PNG screenshot of the page using headless Chromium (Playwright) and returns it as a base64-encoded image that Claude can see and analyze visually.

- Default viewport: 1280×720
- Optional `full_page=true` for full scrollable page capture

## Example output

```
🔍 Analiza HTML: https://example.com

## 📑 Heading hierarchy
✅ Exactly 1 H1
H1: Example Domain

## 🖼️ Images — alt attributes
ℹ️ No images found

## 🔗 Links
Total: 3
✅ All links look correct

## 🏗️ DOM structure
✅ <nav> × 1, <section> × 2, <footer> × 1
⚠️ Missing: <header>, <main>, <article>, <aside>
```

## Installation

```bash
git clone https://github.com/rolleydaniel-ui/web-analyzer-mcp.git
cd web-analyzer-mcp

pip install -r requirements.txt
playwright install chromium
```

## Setup with Claude Code

Option A — CLI command:

```bash
claude mcp add web-analyzer -- python /path/to/web-analyzer-mcp/server.py
```

Option B — add to project `.claude.json` or global `~/.claude.json`:

```json
{
  "mcpServers": {
    "web-analyzer": {
      "command": "python",
      "args": ["/path/to/web-analyzer-mcp/server.py"]
    }
  }
}
```

## Setup with Claude Desktop

Add to `claude_desktop_config.json`:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "web-analyzer": {
      "command": "python",
      "args": ["/path/to/web-analyzer-mcp/server.py"]
    }
  }
}
```

Restart Claude Desktop after adding.

## Tech stack

- **MCP SDK**: [`mcp`](https://pypi.org/project/mcp/) (official Anthropic SDK)
- **HTTP**: `httpx` (async, with SSL fallback)
- **HTML parsing**: `beautifulsoup4` + `lxml`
- **Screenshots**: `playwright` (headless Chromium)
- **Transport**: STDIO

## Project structure

```
web-analyzer-mcp/
├── server.py              # MCP server entry point
├── tools/
│   ├── html_analyzer.py   # analyze_html tool
│   ├── seo_validator.py   # validate_seo tool
│   └── screenshot.py      # screenshot_page tool
└── requirements.txt
```

## License

MIT
