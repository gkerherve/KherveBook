"""Calendar cell model — the Qt-free half of `calcell.py`.

A calendar holds dated entries (an event, a reminder or a note on a
day) and is shown as one of four views: a month grid, a 7-day week,
5 days or 3 days. The 5- and 3-day views run from the shown date, so
Previous / Next step by the view's own length; the month and week
views snap to the month and to the week (Monday first by default).

``source`` is JSON::

    {"kbook_calendar": 1, "view": "month"|"week"|"5day"|"3day",
     "date": "YYYY-MM-DD", "week_start": 0..6 (0 = Monday),
     "entries": [{"date", "time" ("HH:MM" or ""), "title",
                  "notes", "color"}]}

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import calendar as _cal
import datetime
import re

#: (key, label, number of days shown) in the order the view picker lists.
VIEWS = (("month", "Month", 42), ("week", "Week", 7),
         ("5day", "5 Days", 5), ("3day", "3 Days", 3))
VIEW_KEYS = tuple(k for k, _l, _n in VIEWS)
VIEW_LABELS = {k: label for k, label, _n in VIEWS}
_SPAN = {k: n for k, _l, n in VIEWS}

#: (name, hex) entry colours; the first is the default.
COLORS = (("Blue", "#2f6fdb"), ("Green", "#2e9d5b"), ("Orange", "#e07b1f"),
          ("Red", "#d64545"), ("Purple", "#8253c7"), ("Grey", "#6b7682"))
DEFAULT_COLOR = COLORS[0][1]

_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def today() -> datetime.date:
    return datetime.date.today()


def parse_date(text, fallback=None):
    """An ISO date string as a date, or *fallback* (today if None)."""
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return fallback if fallback is not None else today()


def clean_time(text) -> str:
    """``"9:05"`` → ``"09:05"``; anything else → ``""`` (all day)."""
    m = _TIME.match(str(text or "").strip())
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def normalise_entry(raw):
    """One entry with every key present and sane, or None if unusable."""
    if not isinstance(raw, dict):
        return None
    day = parse_date(raw.get("date"), fallback=False)
    if day is False:
        return None
    color = str(raw.get("color") or DEFAULT_COLOR)
    if not re.match(r"^#[0-9a-fA-F]{6}$", color):
        color = DEFAULT_COLOR
    return {"date": day.isoformat(), "time": clean_time(raw.get("time")),
            "title": str(raw.get("title") or "").strip(),
            "notes": str(raw.get("notes") or ""), "color": color}


def default_doc() -> dict:
    return {"kbook_calendar": 1, "view": "month",
            "date": today().isoformat(), "week_start": 0, "entries": []}


def normalise(doc) -> dict:
    """A calendar document with every key present and valid."""
    out = default_doc()
    if not isinstance(doc, dict):
        return out
    if doc.get("view") in VIEW_KEYS:
        out["view"] = doc["view"]
    out["date"] = parse_date(doc.get("date")).isoformat()
    try:
        ws = int(doc.get("week_start", 0))
    except (TypeError, ValueError):
        ws = 0
    out["week_start"] = ws if 0 <= ws <= 6 else 0
    entries = [normalise_entry(e) for e in doc.get("entries") or []]
    out["entries"] = sort_entries([e for e in entries if e])
    return out


def sort_entries(entries):
    """By day, all-day entries first, then by time, then title."""
    return sorted(entries, key=lambda e: (e["date"], e["time"] != "",
                                          e["time"], e["title"].lower()))


def entries_on(entries, day):
    iso = day.isoformat() if hasattr(day, "isoformat") else str(day)
    return [e for e in entries if e["date"] == iso]


def week_start_of(day, week_start=0):
    return day - datetime.timedelta(days=(day.weekday() - week_start) % 7)


def days_for(view, anchor, week_start=0):
    """The dates a view shows around *anchor*, in display order.

    Month: six whole weeks from the week holding the 1st (42 days).
    Week: the 7 days of *anchor*'s week. 5 / 3 days: from *anchor*."""
    if view == "month":
        first = week_start_of(anchor.replace(day=1), week_start)
    elif view == "week":
        first = week_start_of(anchor, week_start)
    else:
        first = anchor
    return [first + datetime.timedelta(days=i)
            for i in range(_SPAN.get(view, 42))]


def step(view, anchor, direction):
    """The anchor one page before (-1) or after (+1)."""
    if view == "month":
        y, m = anchor.year, anchor.month + direction
        y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
        return datetime.date(y, m, min(anchor.day,
                                       _cal.monthrange(y, m)[1]))
    return anchor + datetime.timedelta(days=_SPAN.get(view, 7) * direction)


def title_for(view, anchor, week_start=0):
    """The heading of the shown page: "December 2026", "14 – 20 Dec 2026"."""
    if view == "month":
        return anchor.strftime("%B %Y")
    days = days_for(view, anchor, week_start)
    a, b = days[0], days[-1]
    if a.year != b.year:
        return f"{a.day} {a:%b %Y} – {b.day} {b:%b %Y}"
    if a.month != b.month:
        return f"{a.day} {a:%b} – {b.day} {b:%b %Y}"
    return f"{a.day} – {b.day} {b:%b %Y}"


def weekday_names(week_start=0):
    """Short weekday names in display order."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return names[week_start:] + names[:week_start]


def entry_label(entry) -> str:
    title = entry["title"] or "(untitled)"
    return f"{entry['time']}  {title}" if entry["time"] else title


def to_markdown(doc) -> str:
    """The entries as a Markdown agenda, grouped by day."""
    doc = normalise(doc)
    lines = ["**Calendar**", ""]
    if not doc["entries"]:
        return "\n".join(lines + ["(no entries)"])
    day = None
    for e in doc["entries"]:
        if e["date"] != day:
            day = e["date"]
            d = parse_date(day)
            lines += ["", f"*{d:%A} {d.day} {d:%B %Y}*", ""]
        text = f"- {entry_label(e)}"
        if e["notes"].strip():
            text += " — " + " ".join(e["notes"].split())
        lines.append(text)
    return "\n".join(lines).replace("\n\n\n", "\n\n")


def summary_text(doc, limit=40) -> str:
    """A short agenda for the AI assistant: upcoming entries first."""
    doc = normalise(doc)
    now = today().isoformat()
    upcoming = [e for e in doc["entries"] if e["date"] >= now]
    past = [e for e in doc["entries"] if e["date"] < now]
    rows = [f"{e['date']} {entry_label(e)}"
            + (f" — {' '.join(e['notes'].split())[:80]}"
               if e["notes"].strip() else "")
            for e in (upcoming + past[::-1])[:limit]]
    head = (f"view {VIEW_LABELS[doc['view']]} at {doc['date']}, "
            f"{len(doc['entries'])} entries")
    return head + ("\n" + "\n".join(rows) if rows else "")
