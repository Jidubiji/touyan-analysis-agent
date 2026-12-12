#!/usr/bin/env python3
"""Audit confirmed price pivots and optionally replay one fixed close-based scenario."""
import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class Bar:
    end: str
    high: Decimal
    low: Decimal
    close: Decimal


def instant(text, period):
    """Daily/weekly bars use the last session date. Intraday bars use actual ends."""
    if not isinstance(text, str):
        raise ValueError("end must be an ISO date or timestamp")
    if period.endswith(("m", "h")):
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.utcoffset() is None:
            raise ValueError("intraday end needs a UTC offset")
        return dt
    return date.fromisoformat(text)


def price(value):
    if not isinstance(value, (str, Decimal, int)) or isinstance(value, bool):
        raise ValueError("expected a decimal price")
    try:
        p = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid price") from exc
    if not p.is_finite() or p <= 0:
        raise ValueError("expected finite positive prices")
    return p


def read_bars(stream, cutoff=None):
    reader = csv.DictReader(stream)
    fields = reader.fieldnames or []
    required = {"symbol", "period", "end", "high", "low", "close", "complete"}
    if not required.issubset(fields) or len(set(fields)) != len(fields):
        raise ValueError("need unique CSV headers including " + ", ".join(sorted(required)))
    bars, meta, last, pending = [], None, None, None
    for row in reader:
        try:
            if None in row or any(row[k] is None for k in required):
                raise ValueError("incomplete CSV row")
            current = {k: (row.get(k) or "").strip() for k in ("symbol", "period", "basis")}
            if not current["symbol"] or not re.fullmatch(r"[1-9][0-9]*(m|h|d|w|mo)", current["period"]):
                raise ValueError("need symbol and a period such as 1d, 1w, 60m")
            if meta is None:
                meta = current
                stop = instant(cutoff, meta["period"]) if cutoff else None
            elif meta != current:
                raise ValueError("mixed symbols, periods or price bases")
            label = row["end"].strip()
            stamp = instant(label, meta["period"])
            if last is not None and stamp <= last:
                raise ValueError("duplicate or unordered bar end")
            last = stamp
            if stop is not None and stamp > stop:
                continue
            if pending is not None:
                raise ValueError("unfinished bar inside the analysis window")
            flag = row["complete"].strip().lower()
            if flag in ("false", "0"):
                pending = label
                continue
            if flag not in ("true", "1"):
                raise ValueError("complete must be true/false or 1/0")
            h, l, c = (price(row[k]) for k in ("high", "low", "close"))
            if not l <= c <= h or ("open" in fields and not l <= price(row["open"]) <= h):
                raise ValueError("invalid OHLC range")
            bars.append(Bar(label, h, l, c))
        except ValueError as exc:
            raise ValueError(f"line {reader.line_num}: {exc}") from exc
    if not bars:
        raise ValueError("no complete bars at or before cutoff")
    return meta, bars, pending


def snapshots(bars, windows):
    """Confirm at t using only [t-2k,t]. Evaluate t against levels known at t-1."""
    refs = {k: {"high": [], "low": []} for k in windows}
    crossed = {k: {"high": None, "low": None} for k in windows}
    for i, bar in enumerate(bars):
        by_window = {}
        for k in windows:
            frame = {}
            # Both high and low can be strict extrema on a single outside bar.
            for kind, extreme in (("high", max), ("low", min)):
                pair = refs[k][kind]
                ref = pair[-1]["price"] if pair else None
                position = event = None
                if ref is not None:
                    prev = bars[i - 1].close
                    position = "above" if bar.close > ref else "below" if bar.close < ref else "equal"
                    event = prev <= ref < bar.close if kind == "high" else prev >= ref > bar.close
                    if event:
                        crossed[k][kind] = bar.end
                info = {"prior": pair, "position": position, "cross": event,
                        "last_cross": crossed[k][kind], "confirmed_now": None}
                if i >= 2 * k:
                    j = i - k
                    level = getattr(bars[j], kind)
                    other = extreme(getattr(bars[u], kind) for u in range(i - 2*k, i + 1) if u != j)
                    if (level > other if kind == "high" else level < other):
                        point = {"at": bars[j].end, "known_at": bar.end, "price": level}
                        info["confirmed_now"] = point
                        # Replace the list, leaving snapshots already emitted untouched.
                        refs[k][kind] = (pair + [point])[-2:]
                        crossed[k][kind] = None
                frame[kind] = info
            by_window[str(k)] = frame
        yield {"end": bar.end, "close": bar.close, "windows": by_window}


def replay(meta, bars, plan):
    """One immutable scenario. No fills, scores, or automatically chosen thresholds."""
    keys = {"symbol", "period", "basis", "as_of", "side", "trigger", "invalid", "expires"}
    if not isinstance(plan, dict) or not keys <= plan.keys() or plan.keys() - keys - {"retest"}:
        raise ValueError("unsupported plan fields, see references/structure-audit.md")
    if not meta["basis"] or any(plan[k] != meta[k] for k in meta):
        raise ValueError("plan and CSV need matching symbol, period and explicit price basis")
    if plan["side"] not in ("long", "short") or type(plan.get("retest", False)) is not bool:
        raise ValueError("plan needs long/short and optional boolean retest")
    start, expiry = (instant(plan[k], meta["period"]) for k in ("as_of", "expires"))
    times = [instant(b.end, meta["period"]) for b in bars]
    if start >= expiry or start not in times or (times[-1] >= expiry and expiry not in times):
        raise ValueError("need an actual baseline bar and a later expiry bar when due")
    idx = times.index(start)
    long = plan["side"] == "long"
    trigger, invalid = price(plan["trigger"]), price(plan["invalid"])
    c = bars[idx].close
    lower, upper = (invalid, trigger) if long else (trigger, invalid)
    if lower >= upper or not lower <= c <= upper:
        raise ValueError("baseline close must be between correctly ordered, distinct levels")
    result = {"state": "pending", "break_at": None, "triggered_at": None,
              "ended_at": None, "reason": None}
    for bar, stamp in zip(bars[idx+1:], times[idx+1:]):
        failed = bar.close < invalid if long else bar.close > invalid
        beyond = bar.close > trigger if long else bar.close < trigger
        if failed:
            state = "failed" if result["triggered_at"] else "cancelled"
            result.update(state=state, ended_at=bar.end, reason="invalid_close")
            break
        if result["triggered_at"]:
            continue
        if result["break_at"] is None and beyond:
            result["break_at"] = bar.end
            if plan.get("retest"):
                result["state"] = "waiting_retest"
            else:
                result.update(state="triggered", triggered_at=bar.end)
        elif result["state"] == "waiting_retest":
            # First later bar reaching or passing the level must close back beyond it.
            reached = bar.low <= trigger if long else bar.high >= trigger
            if reached:
                if not beyond:
                    result.update(state="cancelled", ended_at=bar.end, reason="retest_not_held")
                    break
                result.update(state="triggered", triggered_at=bar.end)
        if stamp == expiry and not result["triggered_at"]:
            result.update(state="expired", ended_at=bar.end, reason="deadline")
            break
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--windows", nargs="+", type=int, default=[2, 5], metavar="K")
    parser.add_argument("--as-of", help="inclusive bar-end cutoff in the CSV time convention")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--history", action="store_true", help="output one JSON record per complete bar")
    mode.add_argument("--plan", type=Path, help="review one fixed scenario from a JSON file")
    args = parser.parse_args()
    if any(k < 1 for k in args.windows) or len(set(args.windows)) != len(args.windows):
        parser.error("windows must be distinct positive integers")
    try:
        with args.csv_file.open(encoding="utf-8-sig", newline="") as f:
            meta, bars, unfinished = read_bars(f, args.as_of)
        for snapshot in snapshots(bars, args.windows):
            if args.history:
                print(json.dumps({**meta, **snapshot}, default=str, ensure_ascii=False))
        if not args.history:
            out = {**meta, **snapshot, "complete_count": len(bars), "excluded_unfinished": unfinished}
            if args.plan:
                plan = json.loads(args.plan.read_text(encoding="utf-8-sig"), parse_float=Decimal)
                out["plan"] = plan
                out["review"] = replay(meta, bars, plan)
            print(json.dumps(out, default=str, ensure_ascii=False, indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
