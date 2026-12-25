#!/usr/bin/env python3
"""Northwind Trail Outfitters: offline analyzer for Microsoft Fabric activity events (workspace test-lab).

Reads a JSON file shaped like the Power BI / Fabric Admin REST API response
GET https://api.powerbi.com/v1.0/myorg/admin/activityevents and flags governance signals:
  * access spikes: many events by one user inside a short window, or repeated failed queries
  * unmasked queries: reads of masked columns returned unmasked
  * sensitivity label downgrades
  * endorsement changes (Promoted, Certified, Master data)

Retention facts (Microsoft Learn): GetActivityEvents returns events from the last 28 days, and
StartDateTime and EndDateTime must fall within the same UTC day. Microsoft Purview Audit keeps
records for 180 days by default (Audit Standard), and one year for E5 licensed users under the
default Audit (Premium) policy.

Usage:
  python3 scripts/audit_log_analyzer.py
  python3 scripts/audit_log_analyzer.py --file data/sample_activity_events_test_lab.json --json
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FILE = os.path.join(ROOT, "data", "sample_activity_events_test_lab.json")
LABEL_ORDER = ["Public", "General", "Confidential", "Highly Confidential"]
SPIKE_WINDOW_MIN = 10
SPIKE_THRESHOLD = 4


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", ""))


def load_events(path):
    doc = json.load(open(path, encoding="utf-8"))
    events = doc["activityEventEntities"] if isinstance(doc, dict) else doc
    for e in events:
        e["_t"] = parse_time(e["CreationTime"])
    return sorted(events, key=lambda e: e["_t"])


def access_spikes(events):
    by_user = defaultdict(list)
    for e in events:
        by_user[e["UserId"]].append(e)
    spikes = []
    for user, evs in by_user.items():
        for i, e in enumerate(evs):
            window = [x for x in evs[i:] if x["_t"] - e["_t"] <= timedelta(minutes=SPIKE_WINDOW_MIN)]
            if len(window) >= SPIKE_THRESHOLD:
                failed = sum(1 for x in window if not x.get("IsSuccess", True))
                spikes.append({"user": user, "start": e["CreationTime"], "events": len(window),
                               "failed": failed, "items": sorted({x.get("ItemName", "") for x in window})})
                break
    return spikes


def unmasked_queries(events):
    return [{"time": e["CreationTime"], "user": e["UserId"], "object": e.get("ObjectName"),
             "success": e.get("IsSuccess", True)}
            for e in events if e.get("UnmaskedRead")]


def label_downgrades(events):
    out = []
    for e in events:
        prev, cur = e.get("PreviousSensitivityLabel"), e.get("SensitivityLabel")
        if prev and cur and prev in LABEL_ORDER and cur in LABEL_ORDER and LABEL_ORDER.index(cur) < LABEL_ORDER.index(prev):
            out.append({"time": e["CreationTime"], "user": e["UserId"], "item": e.get("ItemName"),
                        "from": prev, "to": cur})
    return out


def endorsement_changes(events):
    ops = {"PromoteArtifact": "Promoted", "CertifyArtifact": "Certified", "ChangeArtifactEndorsement": None}
    out = []
    for e in events:
        if e["Operation"] in ops:
            out.append({"time": e["CreationTime"], "user": e["UserId"], "item": e.get("ItemName"),
                        "badge": e.get("Endorsement") or ops[e["Operation"]]})
    return out


def main():
    ap = argparse.ArgumentParser(description="Analyze sample Fabric activity events for test-lab")
    ap.add_argument("--file", default=DEFAULT_FILE)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    events = load_events(a.file)
    workspaces = sorted({e.get("WorkspaceName", "") for e in events})
    report = {
        "events": len(events),
        "workspaces": workspaces,
        "first_event": events[0]["CreationTime"] if events else None,
        "last_event": events[-1]["CreationTime"] if events else None,
        "operations": dict(Counter(e["Operation"] for e in events).most_common()),
        "access_spikes": access_spikes(events),
        "unmasked_queries": unmasked_queries(events),
        "label_downgrades": label_downgrades(events),
        "endorsement_changes": endorsement_changes(events),
        "retention": {
            "activity_events_api_days": 28,
            "purview_audit_standard_days": 180,
            "purview_audit_premium_default_days": 365,
        },
    }
    if a.json:
        print(json.dumps(report, indent=2))
        return 0
    print("Northwind Trail Outfitters: Fabric activity events analyzer")
    print("Workspace(s): %s | events: %d | window: %s to %s" % (
        ", ".join(workspaces), report["events"], report["first_event"], report["last_event"]))
    print("Operations:")
    for op, n in report["operations"].items():
        print("  %-28s %d" % (op, n))
    print("-" * 78)
    print("Access spikes (>= %d events by one user within %d minutes):" % (SPIKE_THRESHOLD, SPIKE_WINDOW_MIN))
    for s in report["access_spikes"]:
        print("  %s  %s  events=%d failed=%d  items=%s" % (s["start"], s["user"], s["events"], s["failed"], ", ".join(s["items"])))
    print("Unmasked queries on masked columns:")
    for u in report["unmasked_queries"]:
        print("  %s  %s  %s  success=%s" % (u["time"], u["user"], u["object"], u["success"]))
    print("Sensitivity label downgrades:")
    for d in report["label_downgrades"]:
        print("  %s  %s  %s  %s -> %s" % (d["time"], d["user"], d["item"], d["from"], d["to"]))
    print("Endorsement changes:")
    for c in report["endorsement_changes"]:
        print("  %s  %s  %s  badge=%s" % (c["time"], c["user"], c["item"], c["badge"]))
    print("-" * 78)
    r = report["retention"]
    print("Retention: Activity Events API %d days | Purview Audit (Standard) %d days | Purview Audit (Premium) default %d days"
          % (r["activity_events_api_days"], r["purview_audit_standard_days"], r["purview_audit_premium_default_days"]))
    findings = len(report["access_spikes"]) + len(report["label_downgrades"])
    print("Governance findings to review: %d spike(s), %d unmasked read(s), %d label downgrade(s)" % (
        len(report["access_spikes"]), len(report["unmasked_queries"]), len(report["label_downgrades"])))
    return 0 if findings >= 0 else 1


if __name__ == "__main__":
    sys.exit(main())
