import ssl
import certifi
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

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


async def analyze_html(url: str) -> str:
    """Fetch a page and analyze its HTML structure."""
    try:
        resp = await _fetch(url)
    except httpx.TimeoutException:
        return f"❌ Timeout — strona {url} nie odpowiada w ciągu 15s"
    except httpx.HTTPStatusError as e:
        return f"❌ HTTP {e.response.status_code} — {url}"
    except Exception as e:
        return f"❌ Nie można pobrać strony: {e}"

    soup = BeautifulSoup(resp.text, "lxml")
    sections: list[str] = [f"🔍 **Analiza HTML: {url}**\n"]

    # --- Heading hierarchy ---
    sections.append(_analyze_headings(soup))

    # --- Missing alt attributes ---
    sections.append(_analyze_images(soup))

    # --- Broken / empty links ---
    sections.append(_analyze_links(soup, url))

    # --- Form issues ---
    sections.append(_analyze_forms(soup))

    # --- DOM structure overview ---
    sections.append(_analyze_dom(soup))

    return "\n".join(sections)


def _analyze_headings(soup: BeautifulSoup) -> str:
    lines = ["## 📑 Hierarchia nagłówków"]
    headings = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])

    if not headings:
        lines.append("⚠️ Brak nagłówków na stronie!")
        return "\n".join(lines)

    h1_count = len(soup.find_all("h1"))
    if h1_count == 0:
        lines.append("❌ Brak H1!")
    elif h1_count > 1:
        lines.append(f"⚠️ Znaleziono {h1_count} nagłówków H1 (powinien być 1)")
    else:
        lines.append("✅ Dokładnie 1 nagłówek H1")

    issues = []
    prev_level = 0
    for h in headings:
        level = int(h.name[1])
        text = h.get_text(strip=True)[:80]
        indent = "  " * (level - 1)
        lines.append(f"{indent}{h.name.upper()}: {text}")
        if prev_level and level > prev_level + 1:
            issues.append(f"⚠️ Skok z H{prev_level} do H{level} (pominięto H{prev_level + 1})")
        prev_level = level

    if issues:
        lines.append("\n**Problemy z hierarchią:**")
        lines.extend(issues)
    else:
        lines.append("\n✅ Hierarchia nagłówków jest logiczna")

    return "\n".join(lines)


def _analyze_images(soup: BeautifulSoup) -> str:
    lines = ["## 🖼️ Obrazki — atrybuty alt"]
    images = soup.find_all("img")

    if not images:
        lines.append("ℹ️ Brak obrazków na stronie")
        return "\n".join(lines)

    missing_alt = []
    empty_alt = []
    for img in images:
        src = img.get("src", "[brak src]")[:100]
        if not img.has_attr("alt"):
            missing_alt.append(src)
        elif img["alt"].strip() == "":
            empty_alt.append(src)

    lines.append(f"Łącznie obrazków: {len(images)}")

    if missing_alt:
        lines.append(f"\n❌ **Brak atrybutu alt ({len(missing_alt)}):**")
        for s in missing_alt[:15]:
            lines.append(f"  - `{s}`")
        if len(missing_alt) > 15:
            lines.append(f"  - ... i {len(missing_alt) - 15} więcej")
    else:
        lines.append("✅ Wszystkie obrazki mają atrybut alt")

    if empty_alt:
        lines.append(f"\n⚠️ **Pusty alt (dekoracyjne?) ({len(empty_alt)}):**")
        for s in empty_alt[:10]:
            lines.append(f"  - `{s}`")

    return "\n".join(lines)


def _analyze_links(soup: BeautifulSoup, base_url: str) -> str:
    lines = ["## 🔗 Linki"]
    anchors = soup.find_all("a")

    if not anchors:
        lines.append("ℹ️ Brak linków na stronie")
        return "\n".join(lines)

    no_href = []
    empty_href = []
    hash_only = []
    js_void = []

    for a in anchors:
        text = a.get_text(strip=True)[:60] or "[pusty tekst]"
        href = a.get("href")

        if href is None:
            no_href.append(text)
        elif href.strip() == "":
            empty_href.append(text)
        elif href.strip() == "#":
            hash_only.append(text)
        elif href.strip().startswith("javascript:void"):
            js_void.append(text)

    lines.append(f"Łącznie linków: {len(anchors)}")
    issues_count = len(no_href) + len(empty_href) + len(hash_only) + len(js_void)

    if issues_count == 0:
        lines.append("✅ Wszystkie linki wyglądają poprawnie")
    else:
        if no_href:
            lines.append(f"\n❌ **Brak href ({len(no_href)}):**")
            for t in no_href[:10]:
                lines.append(f"  - `{t}`")
        if empty_href:
            lines.append(f"\n⚠️ **Pusty href ({len(empty_href)}):**")
            for t in empty_href[:10]:
                lines.append(f"  - `{t}`")
        if hash_only:
            lines.append(f"\nℹ️ **Linki # ({len(hash_only)}):**")
            for t in hash_only[:10]:
                lines.append(f"  - `{t}`")
        if js_void:
            lines.append(f"\n⚠️ **javascript:void ({len(js_void)}):**")
            for t in js_void[:10]:
                lines.append(f"  - `{t}`")

    return "\n".join(lines)


def _analyze_forms(soup: BeautifulSoup) -> str:
    lines = ["## 📝 Formularze"]
    forms = soup.find_all("form")

    if not forms:
        lines.append("ℹ️ Brak formularzy na stronie")
        return "\n".join(lines)

    for i, form in enumerate(forms, 1):
        action = form.get("action", None)
        method = form.get("method", "GET").upper()
        lines.append(f"\n**Formularz #{i}** — method={method}, action={action or '❌ BRAK'}")

        inputs = form.find_all(["input", "textarea", "select"])
        missing_labels = []
        for inp in inputs:
            inp_type = inp.get("type", "text")
            if inp_type in ("hidden", "submit", "button", "reset"):
                continue
            inp_id = inp.get("id")
            inp_name = inp.get("name", "[brak name]")
            has_label = False
            if inp_id:
                has_label = bool(form.find("label", attrs={"for": inp_id}))
            if not has_label:
                parent_label = inp.find_parent("label")
                has_label = parent_label is not None
            if not has_label:
                has_label = bool(inp.get("aria-label") or inp.get("aria-labelledby"))
            if not has_label:
                missing_labels.append(f"{inp.name}[name={inp_name}]")

        if missing_labels:
            lines.append(f"  ❌ Pola bez label ({len(missing_labels)}):")
            for ml in missing_labels[:10]:
                lines.append(f"    - `{ml}`")
        else:
            lines.append("  ✅ Wszystkie pola mają label")

        if not action:
            lines.append("  ❌ Formularz nie ma atrybutu action")

    return "\n".join(lines)


def _analyze_dom(soup: BeautifulSoup) -> str:
    lines = ["## 🏗️ Struktura DOM"]

    # Semantic elements
    semantic = ["header", "nav", "main", "article", "section", "aside", "footer"]
    found = {tag: len(soup.find_all(tag)) for tag in semantic if soup.find(tag)}

    if found:
        lines.append("**Elementy semantyczne:**")
        for tag, count in found.items():
            lines.append(f"  ✅ <{tag}> × {count}")
    else:
        lines.append("⚠️ Brak elementów semantycznych (header, nav, main, footer...)")

    missing = [t for t in semantic if t not in found]
    if missing:
        lines.append(f"  ℹ️ Brak: {', '.join(f'<{t}>' for t in missing)}")

    # General stats
    all_tags = soup.find_all(True)
    lines.append(f"\n**Statystyki:**")
    lines.append(f"  - Łączna liczba elementów: {len(all_tags)}")

    scripts = soup.find_all("script")
    styles = soup.find_all("link", rel="stylesheet")
    inline_styles = soup.find_all(style=True)
    lines.append(f"  - Skrypty: {len(scripts)}")
    lines.append(f"  - Arkusze CSS (link): {len(styles)}")
    lines.append(f"  - Elementy z inline style: {len(inline_styles)}")

    # Lang attribute
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        lines.append(f"  - Język: {html_tag['lang']}")
    else:
        lines.append("  ⚠️ Brak atrybutu lang na <html>")

    # Viewport
    viewport = soup.find("meta", attrs={"name": "viewport"})
    if viewport:
        lines.append(f"  ✅ Viewport: {viewport.get('content', '')[:80]}")
    else:
        lines.append("  ❌ Brak meta viewport")

    # Charset
    charset = soup.find("meta", attrs={"charset": True})
    if not charset:
        charset = soup.find("meta", attrs={"http-equiv": "Content-Type"})
    if charset:
        lines.append("  ✅ Charset zdefiniowany")
    else:
        lines.append("  ⚠️ Brak deklaracji charset")

    return "\n".join(lines)
