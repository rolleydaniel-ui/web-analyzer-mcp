"""Web Analyzer MCP Server — analyze HTML, validate SEO, take screenshots."""

from mcp.server.fastmcp import FastMCP
from tools.html_analyzer import analyze_html as _analyze_html
from tools.seo_validator import validate_seo as _validate_seo
from tools.screenshot import screenshot_page as _screenshot_page

mcp = FastMCP("web-analyzer-mcp")


@mcp.tool()
async def analyze_html(url: str) -> str:
    """Analyze HTML structure of a web page.

    Checks heading hierarchy (H1-H6), missing alt attributes on images,
    broken/empty links, form issues (missing labels, missing action),
    and overall DOM structure.

    Args:
        url: Full URL of the page to analyze (e.g. https://example.com)
    """
    return await _analyze_html(url)


@mcp.tool()
async def validate_seo(url: str) -> str:
    """Validate SEO tags and metadata of a web page.

    Checks title, meta description, canonical URL, Open Graph tags,
    Twitter Cards, Schema.org/JSON-LD markup, H1 count, and robots meta tag.

    Args:
        url: Full URL of the page to validate (e.g. https://example.com)
    """
    return await _validate_seo(url)


@mcp.tool()
async def screenshot_page(url: str, full_page: bool = False) -> list:
    """Take a screenshot of a web page and return it as an image.

    Uses Playwright Chromium to render the page at 1280x720 viewport
    and returns a PNG screenshot that Claude can see visually.

    Args:
        url: Full URL of the page to screenshot (e.g. https://example.com)
        full_page: If True, captures the full scrollable page. Default: False (viewport only).
    """
    try:
        b64_data, mime_type = await _screenshot_page(url, full_page)
        return [
            {
                "type": "image",
                "data": b64_data,
                "mimeType": mime_type,
            },
            {
                "type": "text",
                "text": f"📸 Screenshot strony: {url} ({'pełna strona' if full_page else 'viewport 1280x720'})",
            },
        ]
    except RuntimeError as e:
        return [{"type": "text", "text": str(e)}]


if __name__ == "__main__":
    mcp.run(transport="stdio")
