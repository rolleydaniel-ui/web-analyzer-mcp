import json
import ssl
import certifi
import httpx
from bs4 import BeautifulSoup

_ssl_ctx = ssl.create_default_context(cafile=certifi.where())
_client_kwargs = dict(
    timeout=15.0,
    follow_redirects=True,
    headers={"User-Agent": "WebAnalyzerMCP/1.0"},
)


async def _fetch(url: str) -> httpx.Response:
    """Fetch URL with SSL fallback."""
    try:
        async with httpx.AsyncClient(verify=_ssl_ctx, **_client_kwargs) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp
    except (ssl.SSLError, httpx.ConnectError):
        async with httpx.AsyncClient(verify=False, **_client_kwargs) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp


async def validate_seo(url: str) -> str:
    """Fetch a page and validate its SEO tags."""
    try:
        resp = await _fetch(url)
    except httpx.TimeoutException:
        return f"❌ Timeout — strona {url} nie odpowiada w ciągu 15s"
    except httpx.HTTPStatusError as e:
        return f"❌ HTTP {e.response.status_code} — {url}"
    except Exception as e:
        return f"❌ Nie można pobrać strony: {e}"

    soup = BeautifulSoup(resp.text, "lxml")
    sections: list[str] = [f"🔎 **Walidacja SEO: {url}**\n"]

    sections.append(_check_title(soup))
    sections.append(_check_meta_description(soup))
    sections.append(_check_canonical(soup, url))
    sections.append(_check_h1(soup))
    sections.append(_check_robots(soup))
    sections.append(_check_og_tags(soup))
    sections.append(_check_twitter_cards(soup))
    sections.append(_check_jsonld(soup))

    return "\n".join(sections)


def _check_title(soup: BeautifulSoup) -> str:
    lines = ["## 📌 Title"]
    title = soup.find("title")
    if not title or not title.string:
        lines.append("❌ Brak tagu <title>!")
        return "\n".join(lines)

    text = title.string.strip()
    length = len(text)
    lines.append(f"Treść: `{text}`")
    lines.append(f"Długość: {length} znaków")

    if length < 30:
        lines.append("⚠️ Za krótki (zalecane: 30-60 znaków)")
    elif length > 60:
        lines.append("⚠️ Za długi (zalecane: 30-60 znaków, Google ucina ~60)")
    else:
        lines.append("✅ Długość OK")

    return "\n".join(lines)


def _check_meta_description(soup: BeautifulSoup) -> str:
    lines = ["## 📝 Meta Description"]
    meta = soup.find("meta", attrs={"name": "description"})
    if not meta or not meta.get("content"):
        lines.append("❌ Brak meta description!")
        return "\n".join(lines)

    content = meta["content"].strip()
    length = len(content)
    lines.append(f"Treść: `{content[:150]}{'...' if len(content) > 150 else ''}`")
    lines.append(f"Długość: {length} znaków")

    if length < 70:
        lines.append("⚠️ Za krótki (zalecane: 70-160 znaków)")
    elif length > 160:
        lines.append("⚠️ Za długi (zalecane: 70-160 znaków)")
    else:
        lines.append("✅ Długość OK")

    return "\n".join(lines)


def _check_canonical(soup: BeautifulSoup, url: str) -> str:
    lines = ["## 🔗 Canonical URL"]
    canonical = soup.find("link", rel="canonical")
    if not canonical or not canonical.get("href"):
        lines.append("⚠️ Brak tagu canonical")
    else:
        href = canonical["href"]
        lines.append(f"URL: `{href}`")
        if href == url:
            lines.append("✅ Canonical wskazuje na siebie (self-referencing)")
        else:
            lines.append(f"ℹ️ Canonical wskazuje na inny URL")
    return "\n".join(lines)


def _check_h1(soup: BeautifulSoup) -> str:
    lines = ["## 🏷️ Nagłówek H1"]
    h1s = soup.find_all("h1")
    if len(h1s) == 0:
        lines.append("❌ Brak H1 na stronie!")
    elif len(h1s) == 1:
        text = h1s[0].get_text(strip=True)[:100]
        lines.append(f"✅ Dokładnie 1 H1: `{text}`")
    else:
        lines.append(f"⚠️ Znaleziono {len(h1s)} H1 (powinien być dokładnie 1):")
        for h in h1s:
            lines.append(f"  - `{h.get_text(strip=True)[:80]}`")
    return "\n".join(lines)


def _check_robots(soup: BeautifulSoup) -> str:
    lines = ["## 🤖 Robots"]
    robots = soup.find("meta", attrs={"name": "robots"})
    if not robots or not robots.get("content"):
        lines.append("ℹ️ Brak meta robots (domyślnie: index, follow)")
    else:
        content = robots["content"].strip().lower()
        lines.append(f"Wartość: `{content}`")
        if "noindex" in content:
            lines.append("⚠️ Strona ma noindex — NIE będzie indeksowana!")
        if "nofollow" in content:
            lines.append("⚠️ Strona ma nofollow — linki NIE będą śledzone!")
        if "noindex" not in content and "nofollow" not in content:
            lines.append("✅ Strona jest indeksowalna")
    return "\n".join(lines)


def _check_og_tags(soup: BeautifulSoup) -> str:
    lines = ["## 📘 Open Graph"]
    og_tags = {
        "og:title": None,
        "og:description": None,
        "og:image": None,
        "og:url": None,
        "og:type": None,
        "og:site_name": None,
    }

    for key in og_tags:
        meta = soup.find("meta", attrs={"property": key})
        if meta and meta.get("content"):
            og_tags[key] = meta["content"].strip()

    found = {k: v for k, v in og_tags.items() if v}
    missing = [k for k, v in og_tags.items() if not v]

    if not found:
        lines.append("❌ Brak tagów Open Graph!")
        return "\n".join(lines)

    for k, v in found.items():
        display_v = v[:120] + "..." if len(v) > 120 else v
        lines.append(f"  ✅ {k}: `{display_v}`")

    critical_missing = [m for m in missing if m in ("og:title", "og:description", "og:image")]
    if critical_missing:
        lines.append(f"\n  ❌ Brak kluczowych: {', '.join(critical_missing)}")

    optional_missing = [m for m in missing if m not in ("og:title", "og:description", "og:image")]
    if optional_missing:
        lines.append(f"  ℹ️ Brak opcjonalnych: {', '.join(optional_missing)}")

    return "\n".join(lines)


def _check_twitter_cards(soup: BeautifulSoup) -> str:
    lines = ["## 🐦 Twitter Cards"]
    twitter_tags = {
        "twitter:card": None,
        "twitter:title": None,
        "twitter:description": None,
        "twitter:image": None,
        "twitter:site": None,
    }

    for key in twitter_tags:
        meta = soup.find("meta", attrs={"name": key})
        if not meta:
            meta = soup.find("meta", attrs={"property": key})
        if meta and meta.get("content"):
            twitter_tags[key] = meta["content"].strip()

    found = {k: v for k, v in twitter_tags.items() if v}
    if not found:
        lines.append("⚠️ Brak tagów Twitter Cards")
        return "\n".join(lines)

    for k, v in found.items():
        display_v = v[:120] + "..." if len(v) > 120 else v
        lines.append(f"  ✅ {k}: `{display_v}`")

    missing = [k for k, v in twitter_tags.items() if not v]
    if missing:
        lines.append(f"  ℹ️ Brak: {', '.join(missing)}")

    return "\n".join(lines)


def _check_jsonld(soup: BeautifulSoup) -> str:
    lines = ["## 📊 Schema.org / JSON-LD"]
    scripts = soup.find_all("script", attrs={"type": "application/ld+json"})

    if not scripts:
        lines.append("⚠️ Brak JSON-LD structured data")
        return "\n".join(lines)

    lines.append(f"Znaleziono {len(scripts)} bloków JSON-LD:")
    for i, script in enumerate(scripts, 1):
        try:
            data = json.loads(script.string)
            if isinstance(data, dict):
                schema_type = data.get("@type", "brak @type")
                lines.append(f"  ✅ #{i}: @type = `{schema_type}`")
            elif isinstance(data, list):
                types = [item.get("@type", "?") for item in data if isinstance(item, dict)]
                lines.append(f"  ✅ #{i}: tablica z typami: {', '.join(types)}")
        except (json.JSONDecodeError, TypeError):
            lines.append(f"  ❌ #{i}: Niepoprawny JSON!")

    return "\n".join(lines)
