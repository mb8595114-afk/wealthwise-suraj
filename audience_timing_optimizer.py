"""Analyzes @WealthWise_Suraj live video performance by publish hour & updates upload timings."""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
CHANNEL_ID = "UCj-N9ruZT-znTWPp1c_q6SQ"
CHANNEL_HANDLE = "@WealthWise_Suraj"
METRICS_PATH = os.path.join(ROOT, "audience_metrics.json")
REPORT_PATH = os.path.join(ROOT, "progress_reports", "audience_timing_latest.md")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

TIMING_PROFILES: dict[str, dict] = {
    "global_mindset": {
        "label": "Global Behavioral Finance Prime (India Night + Europe + US Morning/Afternoon)",
        "shorts_crons": ("0 14 * * *", "0 18 * * *", "30 0 * * *"),
        "shorts_desc": ("14:00 UTC (7:30 PM IST / 9:00 AM EST)", "18:00 UTC (11:30 PM IST / 1:00 PM EST)", "00:30 UTC (6:00 AM IST / 7:30 PM EST)"),
        "long_cron": "30 16 * * 2,4,6",
        "long_desc": "16:30 UTC (10:00 PM IST / 11:30 AM EST) Tue, Thu, Sat",
        "cleanup_crons": ("15 21 * * *", "45 3 * * *"),
    },
    "india_asia_peak": {
        "label": "India & South Asia Peak (Evening & Night IST)",
        "shorts_crons": ("0 12 * * *", "0 15 * * *", "0 17 * * *"),
        "shorts_desc": ("12:00 UTC (5:30 PM IST)", "15:00 UTC (8:30 PM IST)", "17:00 UTC (10:30 PM IST)"),
        "long_cron": "30 14 * * 2,4,6",
        "long_desc": "14:30 UTC (8:00 PM IST) Tue, Thu, Sat",
        "cleanup_crons": ("15 18 * * *", "30 20 * * *"),
    },
    "us_americas_peak": {
        "label": "US & Americas Prime (EST/PST)",
        "shorts_crons": ("45 15 * * *", "45 0 * * *", "15 4 * * *"),
        "shorts_desc": ("15:45 UTC (10:45 AM EST)", "00:45 UTC (7:45 PM EST)", "04:15 UTC (11:15 PM EST)"),
        "long_cron": "0 23 * * 2,4,6",
        "long_desc": "23:00 UTC (6:00 PM EST) Tue, Thu, Sat",
        "cleanup_crons": ("20 19 * * *", "25 7 * * *"),
    },
}


def _parse_iso_duration_sec(iso_dur: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_dur or "")
    if not m:
        return 0
    h, mins, s = (int(g or 0) for g in m.groups())
    return h * 3600 + mins * 60 + s


def classify_hour_bucket(utc_hour: int) -> str:
    if 8 <= utc_hour <= 12:
        return "india_asia_peak"
    if 13 <= utc_hour <= 19:
        return "global_mindset"
    return "us_americas_peak"


def choose_best_profile(video_rows: list[dict], current_profile: str = "global_mindset") -> tuple[str, str]:
    total_views = sum(v["views"] for v in video_rows)
    if len(video_rows) < 5 or total_views < 25:
        return (
            current_profile if current_profile in TIMING_PROFILES else "global_mindset",
            f"Keeping '{current_profile}' until >=5 videos and >=25 combined views are observed (have {len(video_rows)} videos, {total_views} views).",
        )
    bucket_scores: dict[str, list[float]] = {k: [] for k in TIMING_PROFILES}
    for v in video_rows:
        bucket = classify_hour_bucket(v["utc_hour"])
        bucket_scores[bucket].append(float(v["views"]) * (1.0 + v["engagement_pct"] / 100.0))

    best_bucket, best_avg = current_profile, -1.0
    for bucket, scores in bucket_scores.items():
        if scores:
            avg = sum(scores) / len(scores)
            if avg > best_avg:
                best_avg, best_bucket = avg, bucket
    return best_bucket, f"Selected '{best_bucket}' based on highest average weighted performance score ({best_avg:.2f})."


def fetch_youtube_performance(token_file: str = "yt_token.json") -> tuple[dict, list[dict], str | None]:
    try:
        from googleapiclient.discovery import build
        import upload_youtube as uy

        creds = uy.get_credentials(token_file=os.path.join(ROOT, token_file))
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        ch_res = yt.channels().list(part="statistics,contentDetails", id=CHANNEL_ID).execute()
        items = ch_res.get("items", [])
        if not items:
            return {}, [], f"Channel {CHANNEL_ID} not returned by YouTube API."
        ch = items[0]
        st = ch.get("statistics", {})
        summary = {"subscribers": int(st.get("subscriberCount", 0)), "lifetime_views": int(st.get("viewCount", 0)), "video_count": int(st.get("videoCount", 0))}
        uploads_pl = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        if not uploads_pl:
            return summary, [], None
        pl_res = yt.playlistItems().list(part="contentDetails", playlistId=uploads_pl, maxResults=25).execute()
        vid_ids = [it["contentDetails"]["videoId"] for it in pl_res.get("items", []) if "contentDetails" in it]
        if not vid_ids:
            return summary, [], None
        v_res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(vid_ids)).execute()
        rows: list[dict] = []
        for v in v_res.get("items", []):
            snip, vst = v.get("snippet", {}), v.get("statistics", {})
            pub_dt = datetime.datetime.fromisoformat((snip.get("publishedAt") or "").replace("Z", "+00:00"))
            dur_s = _parse_iso_duration_sec(v.get("contentDetails", {}).get("duration", ""))
            views, likes, comments = int(vst.get("viewCount", 0)), int(vst.get("likeCount", 0)), int(vst.get("commentCount", 0))
            eng = ((likes + comments) / views * 100.0) if views > 0 else 0.0
            rows.append({
                "video_id": v["id"], "title": snip.get("title", ""), "published_utc": pub_dt.isoformat(),
                "utc_hour": pub_dt.hour, "ist_time": pub_dt.astimezone(IST).strftime("%Y-%m-%d %H:%M IST"),
                "format": "short" if dur_s <= 90 else "long", "duration_sec": dur_s,
                "views": views, "likes": likes, "comments": comments, "engagement_pct": round(eng, 2),
            })
        return summary, rows, None
    except Exception as exc:
        return {}, [], f"YouTube performance fetch skipped/unavailable: {type(exc).__name__}: {exc}"


def update_workflow_crons(profile_name: str) -> list[str]:
    profile = TIMING_PROFILES[profile_name]
    changed: list[str] = []
    shorts_path = os.path.join(ROOT, ".github", "workflows", "daily_shorts.yml")
    long_path = os.path.join(ROOT, ".github", "workflows", "alternate_long.yml")
    clean_path = os.path.join(ROOT, ".github", "workflows", "cleanup_published_storage.yml")

    if os.path.exists(shorts_path):
        txt = open(shorts_path, encoding="utf-8").read()
        c1, c2, c3 = profile["shorts_crons"]
        d1, d2, d3 = profile["shorts_desc"]
        new_block = (
            f"  schedule:\n    # Profile: {profile['label']}\n    # Slot 1: {d1}\n    - cron: '{c1}'\n"
            f"    # Slot 2: {d2}\n    - cron: '{c2}'\n    # Slot 3 (Adaptive Gate >=70% retention): {d3}\n    - cron: '{c3}'\n"
        )
        updated = re.sub(r"  schedule:\n(?:    #.*\n|    - cron: .*\n)+", new_block, txt, count=1)
        if updated != txt:
            open(shorts_path, "w", encoding="utf-8", newline="\n").write(updated)
            changed.append(".github/workflows/daily_shorts.yml")

    if os.path.exists(long_path):
        txt = open(long_path, encoding="utf-8").read()
        new_block = f"  schedule:\n    # {profile['long_desc']}\n    - cron: '{profile['long_cron']}'\n"
        updated = re.sub(r"  schedule:\n(?:    #.*\n|    - cron: .*\n)+", new_block, txt, count=1)
        if updated != txt:
            open(long_path, "w", encoding="utf-8", newline="\n").write(updated)
            changed.append(".github/workflows/alternate_long.yml")

    if os.path.exists(clean_path):
        txt = open(clean_path, encoding="utf-8").read()
        cl1, cl2 = profile["cleanup_crons"]
        new_block = f"  schedule:\n    - cron: '{cl1}'\n    - cron: '{cl2}'\n"
        updated = re.sub(r"  schedule:\n(?:    #.*\n|    - cron: .*\n)+", new_block, txt, count=1)
        if updated != txt:
            open(clean_path, "w", encoding="utf-8", newline="\n").write(updated)
            changed.append(".github/workflows/cleanup_published_storage.yml")

    return changed


def write_timing_report(now_ist, summary, rows, chosen_profile, reason, changed_files, api_note) -> str:
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    prof = TIMING_PROFILES[chosen_profile]
    lines = [
        f"# `{CHANNEL_HANDLE}` Audience Timing Optimization Report",
        f"- **Checked:** {now_ist.strftime('%Y-%m-%d %H:%M IST')}",
        f"- **Active Timing Profile:** `{chosen_profile}` — {prof['label']}",
        f"- **Shorts Schedule:** `{prof['shorts_desc'][0]}`, `{prof['shorts_desc'][1]}` (adaptive 3rd: `{prof['shorts_desc'][2]}`)",
        f"- **Long Schedule:** `{prof['long_desc']}`",
        f"- **Decision:** {reason}",
        f"- **Workflows Updated:** `{', '.join(changed_files) if changed_files else 'none (already optimal)'}`",
    ]
    if summary:
        lines.append(f"- **Channel Stats:** `{summary['subscribers']}` subscribers | `{summary['lifetime_views']}` views | `{summary['video_count']}` videos")
    if api_note:
        lines.append(f"- **API Note:** {api_note}")
    lines.extend(["", "## Recent Upload Performance by Hour"])
    if not rows:
        lines.append("- No video metrics fetched yet.")
    else:
        for r in rows[:10]:
            lines.append(f"- `{r['video_id']}` ({r['format']}, {r['ist_time']}) — `{r['views']}` views, `{r['likes']}` likes (`{r['engagement_pct']:.2f}%` eng) — {r['title']}")
    md = "\n".join(lines) + "\n"
    open(REPORT_PATH, "w", encoding="utf-8", newline="\n").write(md)
    return md


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply-workflows", action="store_true")
    ap.add_argument("--force-profile", choices=tuple(TIMING_PROFILES.keys()), default=None)
    ap.add_argument("--push", action="store_true")
    args = ap.parse_args()

    metrics = json.load(open(METRICS_PATH, encoding="utf-8"))
    current_profile = metrics.get("timing_profile", "global_mindset")
    summary, rows, api_note = fetch_youtube_performance()
    if args.force_profile:
        chosen_profile, reason = args.force_profile, f"Forced timing profile '{args.force_profile}'."
    else:
        chosen_profile, reason = choose_best_profile(rows, current_profile=current_profile)

    now_ist = datetime.datetime.now(IST)
    metrics["last_checked"] = now_ist.strftime("%Y-%m-%d")
    metrics["timing_profile"] = chosen_profile
    metrics["decision_note"] = f"{TIMING_PROFILES[chosen_profile]['label']} — {reason}"
    if summary:
        obs = metrics.setdefault("observed_metrics", {})
        obs["subscribers"] = summary["subscribers"]
        obs["lifetime_views"] = summary["lifetime_views"]
    with open(METRICS_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(metrics, f, indent=2)
        f.write("\n")

    changed_files = update_workflow_crons(chosen_profile) if (args.apply_workflows or args.force_profile) else []
    print(write_timing_report(now_ist, summary, rows, chosen_profile, reason, changed_files, api_note))
    if args.push and changed_files:
        subprocess.run(["git", "add", "audience_metrics.json", *changed_files], cwd=ROOT, check=True)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode != 0:
            subprocess.run(["git", "commit", "-m", f"chore: optimize @WealthWise_Suraj upload schedule ({chosen_profile})"], cwd=ROOT, check=True)
            subprocess.run(["git", "push", "origin", "main"], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
