"""Read two saved CID sitemaps. Never infer equivalence or issue redirects."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


def paths(path: Path) -> set[str]:
    rows = ElementTree.parse(path).findall("{*}url/{*}loc")
    if not rows:
        raise ValueError(f"No sitemap entries: {path}")
    result = set()
    for row in rows:
        url = urlsplit((row.text or "").strip())
        if url.scheme not in {"http", "https"} or not url.hostname or url.query or url.fragment:
            raise ValueError(f"Invalid sitemap URL in {path}")
        result.add(url.path or "/")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    args = parser.parse_args()
    old, new = paths(args.old), paths(args.new)
    print(f"old={len(old)} new={len(new)} missing={len(old - new)} added={len(new - old)}")
    for path in sorted(old - new):
        print("review", path)
    for path in sorted(new - old):
        print("added", path)
    return int(bool(old - new))


if __name__ == "__main__":
    raise SystemExit(main())
