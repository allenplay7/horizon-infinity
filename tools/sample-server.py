"""Read Horizon server health at regular intervals without exporting player names."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
import time


def sample(status, players):
    game = status["sample"]["game"]
    if status["phase"] != "running" or game["paused"] or len(game["players"]) != players:
        raise ValueError("Expected an active server with the specified player count")
    return dict(tps=round(game["tps"], 3), chunks=game["chunks"],
                p95_ms=round(game["mspt"]["p95"], 3),
                rss_mib=round(status["sample"]["rss_bytes"] / 1048576, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--players", type=int, default=2)
    args = parser.parse_args()
    if args.interval < 1 or args.seconds < args.interval or args.seconds % args.interval:
        parser.error("Duration must be a positive multiple of the sample interval")
    if args.output.exists():
        parser.error("Choose a new report filename")
    rows = []
    start = time.monotonic()
    pid = None
    for offset in range(0, args.seconds + 1, args.interval):
        time.sleep(max(0, start + offset - time.monotonic()))
        output = subprocess.check_output([args.server, "--dir", args.directory, "status", "--json"], timeout=15)
        status = json.loads(output)
        if pid is not None and status["engine_pid"] != pid:
            raise RuntimeError("Server restarted during measurement")
        pid = status["engine_pid"]
        rows.append(dict(second=round(time.monotonic()-start, 2), **sample(status, args.players)))
    report = dict(players=args.players, samples=rows, median_tps=statistics.median(r["tps"] for r in rows),
                  max_reported_p95_ms=max(r["p95_ms"] for r in rows),
                  peak_sampled_rss_mib=max(r["rss_mib"] for r in rows))
    with args.output.open("x", encoding="utf8") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
    print({k:v for k,v in report.items() if k != "samples"})


if __name__ == "__main__":
    main()
