"""Calendar cell: views, paging, entries, undo and round-trips.

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import datetime
import json

from khervebook import calmodel as cm

D = datetime.date


def test_month_view_is_six_weeks_from_monday():
    days = cm.days_for("month", D(2026, 12, 20))
    assert len(days) == 42
    assert days[0] == D(2026, 11, 30) and days[0].weekday() == 0
    assert D(2026, 12, 1) in days and D(2026, 12, 31) in days


def test_week_and_short_views():
    anchor = D(2026, 12, 20)                     # a Sunday
    assert cm.days_for("week", anchor) == [D(2026, 12, 14) +
                                           datetime.timedelta(days=i)
                                           for i in range(7)]
    assert cm.days_for("week", anchor, week_start=6)[0] == anchor
    assert cm.days_for("5day", anchor) == [anchor + datetime.timedelta(i)
                                           for i in range(5)]
    assert len(cm.days_for("3day", anchor)) == 3


def test_step_pages_by_the_view_length():
    assert cm.step("month", D(2026, 1, 31), 1) == D(2026, 2, 28)
    assert cm.step("month", D(2026, 1, 15), -1) == D(2025, 12, 15)
    assert cm.step("week", D(2026, 12, 20), 1) == D(2026, 12, 27)
    assert cm.step("5day", D(2026, 12, 20), -1) == D(2026, 12, 15)
    assert cm.step("3day", D(2026, 12, 30), 1) == D(2027, 1, 2)


def test_titles():
    assert cm.title_for("month", D(2026, 12, 20)) == "December 2026"
    assert cm.title_for("week", D(2026, 12, 20)) == "14 – 20 Dec 2026"
    assert cm.title_for("3day", D(2026, 12, 31)) == \
        "31 Dec 2026 – 2 Jan 2027"


def test_normalise_drops_bad_entries_and_sorts():
    doc = cm.normalise({"view": "nope", "date": "garbage", "week_start": 9,
                        "entries": [
                            {"date": "2026-12-21", "time": "14:00",
                             "title": "B"},
                            {"date": "2026-12-21", "time": "9:5",
                             "title": "All day"},
                            {"date": "2026-12-21", "time": "9:05",
                             "title": "A", "color": "red"},
                            {"date": "not a date"}, "junk"]})
    assert doc["view"] == "month" and doc["week_start"] == 0
    assert [e["title"] for e in doc["entries"]] == ["All day", "A", "B"]
    assert doc["entries"][1]["time"] == "09:05"
    assert doc["entries"][1]["color"] == cm.DEFAULT_COLOR


def test_markdown_agenda():
    md = cm.to_markdown({"entries": [{"date": "2026-12-24", "time": "18:00",
                                      "title": "Dinner",
                                      "notes": "bring\nwine"}]})
    assert "Thursday 24 December 2026" in md
    assert "- 18:00  Dinner — bring wine" in md


def _nb_with_calendar():
    from khervebook.notebook import NotebookWidget
    nb = NotebookWidget()
    cell = nb.add_cell("calendar", json.dumps(
        {"kbook_calendar": 1, "view": "week", "date": "2026-12-20"}))
    return nb, cell


def test_cell_views_paging_and_boxes(qapp):
    from khervebook.calcell import _DayBox
    _nb, cell = _nb_with_calendar()

    def boxes():
        return [cell.grid.itemAt(i).widget()
                for i in range(cell.grid.count())
                if isinstance(cell.grid.itemAt(i).widget(), _DayBox)]
    assert len(boxes()) == 7
    cell.set_view("month")
    assert len(boxes()) == 42
    cell.set_view("5day")
    assert len(boxes()) == 5
    cell.set_view("3day")
    assert len(boxes()) == 3
    cell.go_next()
    assert cell.anchor == D(2026, 12, 23)
    assert cell.heading.text() == "23 – 25 Dec 2026"
    cell.go_today()
    assert cell.anchor == datetime.date.today()


def test_entries_undo_move_and_round_trip(qapp):
    from khervebook.notebook import FORMAT_VERSION, NotebookWidget
    nb, cell = _nb_with_calendar()
    cell.add_entry(D(2026, 12, 21), "Beamtime", "08:30", "Diamond I09")
    cell.add_entry("2026-12-21", "Group meeting")
    assert [e["title"] for e in cell.entries_on(D(2026, 12, 21))] == \
        ["Group meeting", "Beamtime"]                 # all-day first
    nb.undo()
    assert [e["title"] for e in cell.entries] == ["Beamtime"]
    nb.redo()
    assert len(cell.entries) == 2
    cell.move_entry(1, D(2026, 12, 22))
    assert cell.entries_on(D(2026, 12, 22))[0]["title"] == "Beamtime"
    cell.set_view("month")                 # paging is saved, not undone
    doc = json.loads(nb.to_json())
    assert doc["version"] == FORMAT_VERSION
    nb2 = NotebookWidget()
    nb2.load_json(nb.to_json())
    cal2 = [c for c in nb2.cells if c.CELL_TYPE == "calendar"][0]
    assert cal2.cal_view == "month"
    assert cal2.entries == cell.entries


def test_ipynb_round_trip(qapp):
    from khervebook import ipynb
    _nb, cell = _nb_with_calendar()
    cell.add_entry(D(2026, 12, 25), "Holiday")
    text = ipynb.to_ipynb([cell.to_dict()])
    assert "Holiday" in json.loads(text)["cells"][0]["source"][-1]
    back = ipynb.from_ipynb(text)[0]
    assert back["type"] == "calendar"
    assert json.loads(back["source"])["entries"][0]["title"] == "Holiday"
