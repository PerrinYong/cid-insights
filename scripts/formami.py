"""Trusted CID Insights operator only. Never import in the product or build process."""

import argparse
import json
import os
import re
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ORIGIN = "https://umami.seetheforest.net"
WEBSITES = {
    "staging": "fa95416d-6933-4f64-8e59-3212b4a01cf0",
    "production": "18cddd3b-a9ca-4d27-bb8b-73ec0817b8ae",
}
DOMAIN = "cidinsight.cn"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Agent:
    def __init__(self, token_file: Path | None = None):
        if token_file is None:
            self.token = os.environ.get("FORMAMI_API_TOKEN")
        else:
            try:
                lines = token_file.read_text(encoding="utf-8-sig").splitlines()
            except (OSError, ValueError):
                raise SystemExit("Unable to read private Formami configuration.") from None
            keys = [
                line.partition("=")[2].strip().strip("\"'")
                for line in lines
                if line.startswith("FORMAMI_API_TOKEN=")
            ]
            self.token = keys[0] if len(keys) == 1 else None
        if not self.token or not re.fullmatch(r"(formami|umami)_[A-Za-z0-9._~-]+", self.token):
            raise SystemExit("Missing or invalid FORMAMI_API_TOKEN")
        self.http = build_opener(NoRedirect())
        self.deadline = time.monotonic() + 120
        self.remaining = 60

    def request(self, path, **query):
        self.remaining -= 1
        seconds = self.deadline - time.monotonic()
        if self.remaining < 0 or seconds <= 0:
            raise SystemExit("Query budget exceeded. Narrow the window.")
        url = ORIGIN + "/api" + path + ("?" + urlencode(query) if query else "")
        req = Request(
            url,
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        try:
            with self.http.open(req, timeout=min(15, seconds)) as response:
                body = response.read(5242881)
                if len(body) > 5242880:
                    raise SystemExit("Response exceeds 5 MiB")
                return json.loads(body)
        except HTTPError as exc:
            raise SystemExit(f"Formami HTTP {exc.code}. Check access before retrying.") from None
        except (OSError, ValueError):
            raise SystemExit("Formami unavailable. Recheck before retrying.") from None

    def rows(self, path, **query):
        for page in range(1, 21):
            result = self.request(path, page=page, pageSize=100, **query)
            if result.get("isCapped") or result["page"] != page:
                raise SystemExit("Partial or mismatched page")
            yield from result["data"]
            if page * result["pageSize"] >= result["count"]:
                return
            if len(result["data"]) != result["pageSize"]:
                break
        raise SystemExit("Incomplete pagination. Narrow the window.")


def website(api, environment="staging"):
    site_id = WEBSITES[environment]
    name = "cid-insights-" + environment
    matches = [
        item
        for item in api.rows("/websites", includeTeams="true")
        if item["name"] == name and item["domain"] == DOMAIN
    ]
    if len(matches) != 1 or matches[0]["id"] != site_id:
        raise SystemExit("Website mismatch. Verify the account and environment.")
    verified = api.request("/websites/" + site_id)
    if (verified["id"], verified["name"], verified["domain"]) != (site_id, name, DOMAIN):
        raise SystemExit("Website verification failed")
    return site_id


def reading(rows, environment="staging"):
    # Never persist or display session identifiers, raw columns or event payloads.
    latest = {}
    for row in rows:
        data = dict(zip(row["propertyKeys"], row["propertyValues"], strict=True))
        if data.get("product") != "cid-insights" or data.get("environment") != environment:
            raise SystemExit("Unexpected product/environment in page summary")
        if data.get("synthetic") != ("true" if environment == "staging" else "false"):
            raise SystemExit("Unexpected synthetic flag")
        if environment == "production" and data.get("access_type") != "manual":
            continue
        key = row["sessionId"], data["page_id"]
        seq = int(float(data["snapshot_seq"]))
        if key not in latest or seq > latest[key][0]:
            latest[key] = seq, data, row["createdAt"]
    active, visitors = set(), set()
    activity_days = {}
    versions, sources, features, daily = Counter(), Counter(), Counter(), Counter()
    for (session, _), (_, data, date) in latest.items():
        visitors.add(session)
        version = data["product_version"]
        versions[version if re.fullmatch("[0-9a-f]{7,40}", version) else "other"] += 1
        source = data["entry_channel"]
        sources[
            source
            if source
            in {"email", "organic", "social", "referral", "internal", "paid", "other", "unknown"}
            else "other"
        ] += 1
        page = data["page_key"].split(":")[-1]
        detail = page in {
            "project",
            "macro-report",
            "signal-detail",
            "matrix-detail",
            "chart-dataset",
        }
        if detail and float(data["active_ms"]) >= 10000:
            active.add(session)
            features[page] += 1
            day = datetime.fromisoformat(date).astimezone(UTC).date()
            daily[day.isoformat()] += 1
            activity_days.setdefault(session, set()).add(day)
    cohorts = Counter()
    returns = Counter()
    for days in activity_days.values():
        first = min(days)
        cohorts[first.isoformat()] += 1
        for day in days:
            distance = (day - first).days
            if distance in {1, 7, 30}:
                returns[first.isoformat(), distance] += 1
    return {
        "pageInstances": len(latest),
        "pagesByVersion": versions,
        "pagesByEntryChannel": sources,
        "qualifiedPagesByFeature": features,
        "qualifiedPagesByLastSnapshotDay": daily,
        "readingSessions": len(active),
        "summarySessions": len(visitors),
        "activationProxy": len(active) / len(visitors) if visitors else None,
        "readingCohorts": [
            {
                "firstObservedDay": day,
                "sessions": count,
                "observedReturns": {
                    f"D{n}": returns[day, n] for n in (1, 7, 30) if returns[day, n]
                },
            }
            for day, count in sorted(cohorts.items())
        ],
    }


def report(api, site_id, start, end, environment="staging"):
    prefix = "/websites/" + site_id
    window = dict(startAt=start, endAt=end, timezone="UTC")
    stats = api.request(prefix + "/stats", **window, compare="prev")
    realtime = api.request("/realtime/" + site_id)
    report = {
        "window": window,
        "currentAndPrevious": stats,
        "realtimeTotals": realtime["totals"],
        "views": api.request(prefix + "/pageviews", **window, unit="day"),
        "events": api.request(prefix + "/events/series", **window, unit="day"),
        "retention": api.request(prefix + "/retention", **window),
    }
    for kind in ("path", "event"):
        top = api.request(prefix + "/metrics", **window, type=kind, limit=50, offset=0)
        report[kind + "Top50"] = top
    for edition in ("", "/en"):
        steps = [
            {"type": "path", "value": edition + "/projects"},
            {"type": "event", "value": "download_clicked"},
        ]
        report["exportFunnel" + (edition or "/zh")] = api.request(
            prefix + "/funnels/stats", **window, window=30, steps=json.dumps(steps)
        )
    report["reading"] = reading(
        api.rows(prefix + "/event-data-pivot", **window, eventName="page_summary"), environment
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "report"])
    parser.add_argument("--days", type=int, default=7, choices=range(1, 91))
    parser.add_argument("--environment", choices=WEBSITES, default="staging")
    parser.add_argument("--start-ms", type=int)
    parser.add_argument("--end-ms", type=int)
    parser.add_argument("--token-file", type=Path, help="Private Formami env file, outside Git")
    args = parser.parse_args()
    api = Agent(args.token_file)
    site_id = website(api, args.environment)
    result = {
        "name": "cid-insights-" + args.environment,
        "domain": DOMAIN,
        "id": site_id,
        "endpoint": ORIGIN,
    }
    if args.action == "report":
        end = args.end_ms if args.end_ms is not None else int(time.time() * 1000)
        start = args.start_ms if args.start_ms is not None else end - args.days * 86400000
        if not 0 <= start < end <= start + 90 * 86400000:
            parser.error("Choose a positive window of at most 90 days.")
        result.update(report(api, site_id, start, end, args.environment))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, AttributeError):
        raise SystemExit("Unexpected Formami schema. No partial results reported.") from None
