"""
System logs controller.
Reads from Python's logging handlers — no DB model needed.
Falls back gracefully if no file handler is configured.
Requires logs:read permission — enforced in middleware.
"""
import logging
import os
import re
from datetime import datetime, timezone
from flask import render_template, request, current_app


# Log levels available for filtering
LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Regex to parse a standard Python log line:
# 2026-03-20 14:32:01,123 INFO app.modules.auth ...  message
_LOG_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<time>\d{2}:\d{2}:\d{2})"
    r"\s+(?P<level>DEBUG|INFO|WARNING|ERROR|CRITICAL)\s+"
    r"(?P<logger>\S+)\s+(?P<message>.+)$"
)


def index():
    # ── Query params ──────────────────────────────────────────
    page       = request.args.get("page", 1, type=int)
    per_page   = 50
    level      = request.args.get("level", "").upper()
    search     = request.args.get("q", "").strip()
    date_from  = request.args.get("date_from", "")
    date_to    = request.args.get("date_to", "")

    # ── Read log file ─────────────────────────────────────────
    raw_lines = _read_log_file()
    entries   = _parse_lines(raw_lines)

    # ── Filter ────────────────────────────────────────────────
    if level and level in LOG_LEVELS:
        entries = [e for e in entries if e["level"] == level]

    if search:
        q = search.lower()
        entries = [e for e in entries if q in e["message"].lower() or q in e["logger"].lower()]

    if date_from:
        try:
            df = datetime.strptime(date_from, "%Y-%m-%d").date()
            entries = [e for e in entries if e["date"] >= df]
        except ValueError:
            pass

    if date_to:
        try:
            dt = datetime.strptime(date_to, "%Y-%m-%d").date()
            entries = [e for e in entries if e["date"] <= dt]
        except ValueError:
            pass

    # Most recent first
    entries.reverse()

    # ── Paginate manually ─────────────────────────────────────
    total      = len(entries)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page       = max(1, min(page, total_pages))
    offset     = (page - 1) * per_page
    page_items = entries[offset:offset + per_page]

    # ── Level counts for summary badges ───────────────────────
    level_counts = {lvl: sum(1 for e in entries if e["level"] == lvl) for lvl in LOG_LEVELS}

    pagination = {
        "page": page,
        "pages": total_pages,
        "total": total,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "prev_num": page - 1,
        "next_num": page + 1,
    }

    return render_template(
        "logs/index.html",
        entries=page_items,
        pagination=pagination,
        level_counts=level_counts,
        log_levels=LOG_LEVELS,
        filters={"level": level, "q": search, "date_from": date_from, "date_to": date_to},
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _read_log_file() -> list[str]:
    """Read today's log + all rotated backups, merged in chronological order."""
    import glob

    for handler in logging.root.handlers:
        if hasattr(handler, "baseFilename"):
            base = handler.baseFilename
            lines = []

            # Read rotated files oldest-first, then today's file last
            rotated = sorted(glob.glob(base + ".*"))
            for path in rotated:
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        lines.extend(f.readlines())
                except OSError:
                    pass

            # Today's active file
            try:
                with open(base, "r", encoding="utf-8", errors="replace") as f:
                    lines.extend(f.readlines())
            except OSError:
                pass

            return lines

    return []


def _parse_lines(lines: list[str]) -> list[dict]:
    entries = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = _LOG_RE.match(line)
        if m:
            try:
                date = datetime.strptime(m.group("date"), "%Y-%m-%d").date()
            except ValueError:
                date = None
            entries.append({
                "date":    date,
                "time":    m.group("time"),
                "level":   m.group("level"),
                "logger":  m.group("logger"),
                "message": m.group("message"),
                "raw":     line,
            })
        else:
            # Unparseable line — show as raw INFO
            entries.append({
                "date":    None,
                "time":    "—",
                "level":   "INFO",
                "logger":  "—",
                "message": line,
                "raw":     line,
            })
    return entries