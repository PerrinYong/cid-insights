"""Export the same public sitemap served by FastAPI for offline verification."""

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api/src"))
from cid_insights_api.sitemap import build  # noqa: E402

if __name__ == "__main__":
    import json
    from urllib.request import urlopen

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("dest", type=Path)
    parser.add_argument("--from-cn", action="store_true", help="Read public data via the CN host")
    args = parser.parse_args()
    origin = args.origin
    if args.from_cn:
        import deployment

        env = deployment.load_target_environment("cn")
        if origin != deployment.public_api_url(env):
            parser.error("The origin must match the configured CN site")
        connection = deployment.EcsConnection.from_environment(env)

        def fetch(path):
            return json.loads(
                subprocess.check_output(
                    [
                        *deployment.ssh_arguments(connection),
                        "curl",
                        "-fsS",
                        "--max-time",
                        "30",
                        f"http://127.0.0.1:18080/api/v1/web-releases/{path}",
                    ]
                )
            )
    else:

        def fetch(path):
            with urlopen(f"{origin}/api/v1/web-releases/{path}", timeout=30) as response:
                return json.load(response)

    sitemap = build(origin, fetch)
    directory = args.dest
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "sitemap.xml").write_bytes(sitemap)
    (directory / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {origin}/sitemap.xml\n",
        encoding="utf-8",
        newline="\n",
    )
