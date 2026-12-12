import html
import re
import sys
import urllib.request
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
README_PATH = BASE_DIR / "README.md"
INVALID_FS_CHARS = r'[\\/:*?"<>|]'


def fetch_html(url: str) -> str:
    print(f"[1/4] Fetching page: {url}")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html_text = resp.read().decode("utf-8", errors="replace")
    print(f"[1/4] Downloaded {len(html_text)} bytes")
    return html_text


def strip_tags(raw: str) -> str:
    text = re.sub(r"<[^>]+>", "", raw)
    return html.unescape(text).strip()


def parse_crackme(url: str) -> dict:
    page = fetch_html(url)

    title_match = re.search(
        r'<meta\s+property=["\']og:title["\']\s+content=(?:"([^"]*)"|\'([^\']*)\')',
        page,
        re.S | re.I,
    )
    if title_match:
        raw_title = title_match.group(1) if title_match.group(1) is not None else title_match.group(2)
        title = html.unescape(raw_title).strip()
    else:
        h3_match = re.search(r"<h3>(.*?)</h3>", page, re.S | re.I)
        title = strip_tags(h3_match.group(1)) if h3_match else "Unknown_Crackme"

    fields: list[tuple[str, str]] = []
    col_blocks = re.findall(
        r'<div\s+class="column col-3"[^>]*>(.*?)</div>',
        page,
        re.S | re.I,
    )
    for block in col_blocks:
        p_match = re.search(r"<p>(.*?)(?:</p>|$)", block, re.S | re.I)
        if not p_match:
            continue
        inner = p_match.group(1)
        if "<br>" not in inner.lower() and ":" not in inner:
            continue
        parts = re.split(r"<br\s*/?>", inner, maxsplit=1, flags=re.I)
        if len(parts) == 2:
            key = strip_tags(parts[0]).rstrip(":").strip()
            val = strip_tags(parts[1]).strip()
            if key and val:
                fields.append((key, val))

    desc_match = re.search(
        r'<p><b>Description</b></p>\s*<p><span[^>]*>(.*?)</span></p>',
        page,
        re.S | re.I,
    )
    description = html.unescape(desc_match.group(1)).replace("\r\n", "\n").strip() if desc_match else ""

    labels = [
        strip_tags(lbl)
        for lbl in re.findall(
            r'<a[^>]*class="[^"]*label-chip[^"]*"[^>]*>(.*?)</a>',
            page,
            re.S | re.I,
        )
    ]
    labels = [lbl for lbl in labels if lbl]

    return {
        "url": url,
        "title": title,
        "fields": fields,
        "field_map": dict(fields),
        "description": description,
        "labels": labels,
    }


def sanitize_name(name: str) -> str:
    return re.sub(INVALID_FS_CHARS, "_", name).strip()


def build_description_markdown(data: dict) -> str:
    lines = [f"# [{data['title']}]({data['url']})", ""]
    for key, val in data["fields"]:
        lines.extend([f"{key}:", val, ""])

    lines.extend(["Description:", "", data["description"] or "No description."])

    if data["labels"]:
        lines.extend(["", "Labels:", ", ".join(data["labels"])])

    return "\n".join(lines).rstrip() + "\n"


def update_readme(data: dict) -> None:
    if not README_PATH.exists():
        print("[4/4] README.md not found, skipping")
        return

    content = README_PATH.read_text(encoding="utf-8")
    if data["url"] in content:
        print("[4/4] Entry already exists in README.md, skipping")
        return

    fmap = data["field_map"]
    arch = fmap.get("Arch", "x86-64")
    platform = fmap.get("Platform", "Windows")

    if "Difficulty" in fmap:
        rating_part = f"Difficulty: {fmap['Difficulty']}"
    elif "Points" in fmap:
        rating_part = f"Points: {fmap['Points']}"
    else:
        rating_part = "Difficulty: N/A"

    entry = f"**[{data['title']}]({data['url']})** ({arch}, {platform}, {rating_part})"

    marker = "## Tools Used"
    if marker in content:
        prefix = "" if content.split(marker, 1)[0].endswith("\n\n") else "\n"
        content = content.replace(marker, f"{prefix}{entry}\n\n{marker}", 1)
    else:
        content = content.rstrip() + f"\n\n{entry}\n"

    README_PATH.write_text(content, encoding="utf-8")
    print(f"[4/4] Added to README.md: {entry}")


def main() -> None:
    if len(sys.argv) >= 2:
        url = sys.argv[1].strip()
    else:
        url = input("Enter crackme's URL: ").strip()

    if not url:
        print("Error: URL is required.")
        sys.exit(1)

    data = parse_crackme(url)
    fmap = data["field_map"]
    arch = sanitize_name(fmap.get("Arch", "x86-64"))
    platform = sanitize_name(fmap.get("Platform", "Windows"))
    folder_name = sanitize_name(data["title"])
    file_stem = folder_name.replace(" ", "_")

    print(f"[2/4] Parsed: title='{data['title']}', arch='{arch}', platform='{platform}', fields={len(data['fields'])}")

    target_dir = BASE_DIR / "write_ups" / arch / platform / folder_name
    target_dir.mkdir(parents=True, exist_ok=True)
    print(f"[3/4] Directory ready: {target_dir}")

    desc_path = target_dir / f"{file_stem}.md"
    if not desc_path.exists():
        desc_path.write_text(build_description_markdown(data), encoding="utf-8")
        print(f"[3/4] Created description file: {desc_path.name}")
    else:
        print(f"[3/4] Description file already exists, skipping: {desc_path.name}")

    writeup_path = target_dir / "write_up.md"
    if not writeup_path.exists():
        writeup_path.write_text("", encoding="utf-8")
        print(f"[3/4] Created write-up file: {writeup_path.name}")
    else:
        print(f"[3/4] Write-up file already exists, skipping: {writeup_path.name}")

    update_readme(data)
    print("Done!")


if __name__ == "__main__":
    main()
