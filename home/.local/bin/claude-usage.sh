#!/usr/bin/env python3
"""
Waybar custom module: estimates Claude Code token usage / API-equivalent cost
by scanning local session transcripts in ~/.claude/projects/**/*.jsonl.

This is an estimate (transcripts don't record which auth/billing method was
used), not an authoritative bill.
"""
import json
import os
import glob
import datetime as dt

# USD per 1M tokens: input, output, then cache write multipliers of input,
# and cache read multiplier of input (standard Anthropic ratios).
PRICING = {
    "claude-opus-5":      {"input": 5.00, "output": 25.00},
    "claude-sonnet-5":    {"input": 2.00, "output": 10.00},
    "claude-sonnet-4-6":  {"input": 3.00, "output": 15.00},
    "claude-haiku-4-5":   {"input": 1.00, "output": 5.00},
}
DEFAULT_PRICING = PRICING["claude-sonnet-5"]
CACHE_WRITE_5M_MULT = 1.25
CACHE_WRITE_1H_MULT = 2.00
CACHE_READ_MULT = 0.10

PROJECTS_DIR = os.path.expanduser("~/.claude/projects")


def price_for(model):
    return PRICING.get(model, DEFAULT_PRICING)


def cost_for_usage(model, usage):
    p = price_for(model)
    input_tok = usage.get("input_tokens", 0) or 0
    output_tok = usage.get("output_tokens", 0) or 0
    cache_read = usage.get("cache_read_input_tokens", 0) or 0

    cache_creation = usage.get("cache_creation") or {}
    write_5m = cache_creation.get("ephemeral_5m_input_tokens")
    write_1h = cache_creation.get("ephemeral_1h_input_tokens")
    if write_5m is None and write_1h is None:
        # no breakdown available, assume default (5m) ephemeral cache
        write_5m = usage.get("cache_creation_input_tokens", 0) or 0
        write_1h = 0
    write_5m = write_5m or 0
    write_1h = write_1h or 0

    cost = (
        input_tok * p["input"]
        + output_tok * p["output"]
        + cache_read * p["input"] * CACHE_READ_MULT
        + write_5m * p["input"] * CACHE_WRITE_5M_MULT
        + write_1h * p["input"] * CACHE_WRITE_1H_MULT
    ) / 1_000_000

    tokens = input_tok + output_tok + cache_read + write_5m + write_1h
    return cost, tokens


def fmt_tokens(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def main():
    now_local = dt.datetime.now().astimezone()
    today = now_local.date()
    week_start = today - dt.timedelta(days=today.weekday())
    cutoff_mtime = (
        dt.datetime.combine(week_start, dt.time.min)
        .astimezone()
        .timestamp()
    )

    today_cost = today_tokens = 0.0
    week_cost = week_tokens = 0.0
    per_model_today = {}
    days = {}  # date -> cost, for the tooltip's week breakdown

    files = glob.glob(os.path.join(PROJECTS_DIR, "**", "*.jsonl"), recursive=True)
    for path in files:
        try:
            if os.path.getmtime(path) < cutoff_mtime:
                continue
        except OSError:
            continue
        try:
            with open(path, "r", errors="ignore") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    message = entry.get("message")
                    if not isinstance(message, dict):
                        continue
                    usage = message.get("usage")
                    if not isinstance(usage, dict):
                        continue
                    ts = entry.get("timestamp")
                    if not ts:
                        continue
                    try:
                        when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    except ValueError:
                        continue
                    when_local = when.astimezone()
                    entry_date = when_local.date()
                    if entry_date < week_start:
                        continue

                    model = message.get("model", "unknown")
                    cost, tokens = cost_for_usage(model, usage)

                    week_cost += cost
                    week_tokens += tokens
                    days[entry_date] = days.get(entry_date, 0.0) + cost

                    if entry_date == today:
                        today_cost += cost
                        today_tokens += tokens
                        per_model_today[model] = per_model_today.get(model, 0.0) + cost
        except OSError:
            continue

    text = f" ${today_cost:0.2f}"

    tooltip_lines = [
        f"Today: ${today_cost:.2f} ({fmt_tokens(int(today_tokens))} tok)",
        f"This week: ${week_cost:.2f} ({fmt_tokens(int(week_tokens))} tok)",
        "",
        "By model today:",
    ]
    if per_model_today:
        for model, cost in sorted(per_model_today.items(), key=lambda kv: -kv[1]):
            tooltip_lines.append(f"  {model}: ${cost:.2f}")
    else:
        tooltip_lines.append("  (none)")

    tooltip_lines.append("")
    tooltip_lines.append("Last 7 days:")
    for i in range(7):
        d = week_start + dt.timedelta(days=i)
        if d > today:
            break
        tooltip_lines.append(f"  {d.strftime('%a %d')}: ${days.get(d, 0.0):.2f}")

    tooltip_lines.append("")
    tooltip_lines.append("Estimated API-equivalent cost, not a bill.")

    out = {
        "text": text,
        "tooltip": "\n".join(tooltip_lines),
        "class": "claude-usage",
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
