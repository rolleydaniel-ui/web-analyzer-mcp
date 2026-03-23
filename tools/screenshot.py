import base64
from playwright.async_api import async_playwright


async def screenshot_page(url: str, full_page: bool = False) -> tuple[str, str]:
    """Take a screenshot of a page. Returns (base64_data, mime_type)."""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 720},
                locale="pl-PL",
            )
            page = await context.new_page()

            await page.goto(url, wait_until="networkidle", timeout=20000)
            await page.wait_for_timeout(1000)

            screenshot_bytes = await page.screenshot(
                full_page=full_page,
                type="png",
            )

            await browser.close()

            b64 = base64.standard_b64encode(screenshot_bytes).decode("ascii")
            return b64, "image/png"

    except Exception as e:
        raise RuntimeError(f"Nie można zrobić screenshota {url}: {e}")
