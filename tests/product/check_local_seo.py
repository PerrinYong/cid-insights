"""Opt-in full URL audit of the loopback test stack, never the production host."""

import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx

ORIGIN = os.environ.get("CID_WEB_BASE_URL") or "http://127.0.0.1:43881"
if ORIGIN not in {f"http://127.0.0.1:{port}" for port in (43881, 43882, 43883)}:
    raise ValueError("Use a local SEO test container")


def check() -> None:
    with httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client:
        sitemap = client.get("/sitemap.xml")
        sitemap.raise_for_status()
        release = sitemap.headers["X-CID-Release"]
        urls = [item.text for item in ET.fromstring(sitemap.content).findall("{*}url/{*}loc")]
        assert len(urls) == len(set(urls)) and len(urls) >= 9
        assert all(url.startswith(ORIGIN + "/") and "?" not in url for url in urls)

        def verify(url):
            response = client.get(url)
            body = response.text
            if not (
                response.status_code == 200
                and response.headers.get("X-CID-Release")
                == (None if url in {ORIGIN + "/about", ORIGIN + "/en/about"} else release)
                and "noindex" not in response.headers.get("X-Robots-Tag", "")
                and re.findall(r'<link rel="canonical" href="([^"]+)"', body) == [url]
                and '<meta name="robots" content="index,follow' in body
                and re.search("<title>[^<]+</title>", body)
                and len(re.findall("<h1>[^<]+</h1>", body)) == 1
                and '<meta name="description" content="' in body
            ):
                return url, response.status_code
            return re.search("<title>([^<]+)</title>", body).group(1)

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(verify, urls))
        errors = [item for item in results if isinstance(item, tuple)]
        print(f"{release}: {len(urls)} unique URLs, {len(errors)} failures")
        assert not errors, errors[:10]
        titles = Counter(
            title for url, title in zip(urls, results, strict=True) if "/projects/" in url
        )
        duplicates = [title for title, count in titles.items() if count > 1]
        print(f"{len(titles)} project titles, {len(duplicates)} duplicate groups")
        assert not duplicates, duplicates[:5]


def check_switch() -> None:
    mode = Path(__file__).resolve().parents[2] / ".local/seo-check/mode"
    original = mode.read_text()
    try:
        with httpx.Client(base_url=ORIGIN, trust_env=False, timeout=60) as client:
            current = client.get("/api/v1/web-releases/current").json()
            assert current["release_id"] == "web-release-" + original.strip()
            path = f"/api/v1/web-releases/{current['release_id']}/documents/projects/pages/001.json"
            project = "/projects/" + client.get(path).json()["projects"][0]["project_id"]
            for case in ("b", "offline", "mixed", "incomplete", "a"):
                mode.write_text(case)
                for url in ("/about", "/en/about"):
                    response = client.get(url)
                    assert response.status_code == 200 and "Perrin Yong" in response.text
                    assert "X-CID-Release" not in response.headers
                for url in ("/", "/en/", project, "/en" + project, "/sitemap.xml"):
                    broken = case in {"offline", "mixed"} or (
                        case == "incomplete" and url not in {"/", "/en/"}
                    )
                    for method in ("GET", "HEAD"):
                        response = client.request(method, url)
                        assert response.status_code == (503 if broken else 200), (case, url)
                        if broken:
                            assert response.headers["Retry-After"] == "60"
                            assert 'type="module"' not in response.text
                        else:
                            assert response.headers["X-CID-Release"] == f"web-release-{case}"
            print("GET and HEAD release switch and failure checks passed")
    finally:
        mode.write_text(original)


if __name__ == "__main__":
    check()
    check_switch()
