#!/usr/bin/env python3
"""Phase 8: pull pipeline stats from Jenkins to compare against your manual baseline.

Usage:
  JENKINS_URL=http://host:8080 JENKINS_USER=admin JENKINS_TOKEN=xxxx \
  python3 scripts/metrics.py "demo-app/release%2F1.0" [--baseline-minutes 120]

Job path uses Jenkins URL form: folder/job, with branch names URL-encoded.
"""
import argparse
import base64
import json
import os
import statistics
import urllib.request


def fetch(url, user, token):
    req = urllib.request.Request(url)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job", help="e.g. demo-app/release%%2F1.0")
    ap.add_argument("--baseline-minutes", type=float, help="manual deployment time per release, for comparison")
    a = ap.parse_args()

    base = os.environ["JENKINS_URL"].rstrip("/")
    user, token = os.environ["JENKINS_USER"], os.environ["JENKINS_TOKEN"]
    path = "/job/".join([""] + a.job.split("/"))
    tree = "builds[number,result,duration,timestamp]{0,100}"
    data = fetch(f"{base}{path}/api/json?tree={tree}", user, token)

    builds = [b for b in data["builds"] if b["result"]]
    if not builds:
        raise SystemExit("no finished builds found")

    ok = [b for b in builds if b["result"] == "SUCCESS"]
    failed = [b for b in builds if b["result"] in ("FAILURE", "UNSTABLE")]
    # Duration includes time waiting at approval gates, so it overstates machine time.
    mins = [b["duration"] / 60000 for b in ok]

    print(f"builds finished       : {len(builds)}")
    print(f"success / failed      : {len(ok)} / {len(failed)}")
    print(f"release failure rate  : {len(failed) / len(builds):.1%}")
    if mins:
        print(f"median success time   : {statistics.median(mins):.1f} min (includes approval wait)")
        if a.baseline_minutes:
            cut = 1 - statistics.median(mins) / a.baseline_minutes
            print(f"vs manual baseline    : {a.baseline_minutes:.0f} min -> {cut:.0%} reduction")


if __name__ == "__main__":
    main()
