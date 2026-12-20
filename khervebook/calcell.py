"""Calendar cell — a month / week / 5-day / 3-day calendar in a notebook.

Each day is a box listing its entries (an event, a reminder or a note,
with an optional time, notes and a colour). Double-click a day to add
an entry, double-click an entry to edit it, drag an entry to another
day to move it. Previous / Today / Next page through the calendar and
the view buttons switch between Month, Week, 5 Days and 3 Days.

The data model is `calmodel`; ``source`` is its JSON document. Entry
edits are reported through ``source_edited`` for undo; paging and
switching view are saved but are not undo steps.

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import json

from PyQt5.QtCore import QDate, QMimeData, QRectF, QSize, Qt, QTime, pyqtSignal
from PyQt5.QtGui import QColor, QDrag, QPainter
from PyQt5.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox,
                             QComboBox, QDateEdit, QDialog,
                             QDialogButtonBox, QFormLayout, QFrame,
                             QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMenu,
                             QPlainTextEdit, QPushButton, QStyle,
                             QStyledItemDelegate, QTimeEdit, QVBoxLayout,
                             QWidget)

from . import calmodel as cm
from .cells import CELL_CLASSES, CellWidget
from .icons import icon

_MIME = "application/x-kbook-calendar-entry"
_BORDER = "#dde3ea"


class _EntryDialog(QDialog):
    """Add or edit one entry. ``deleted`` is set when Delete was pressed."""

    def __init__(self, entry, parent=None, editing=False):
        super().__init__(parent)
        self.setWindowTitle("Edit Entry" if editing else "New Entry")
        self.deleted = False
        form = QFormLayout(self)
        self.title_edit = QLineEdit(entry["title"])
        self.title_edit.setPlaceholderText("Meeting, beamtime, reminder…")
        form.addRow("Title", self.title_edit)
        self.date_edit = QDateEdit(QDate.fromString(entry["date"],
                                                    Qt.ISODate))
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("ddd d MMM yyyy")
        form.addRow("Date", self.date_edit)
        row = QHBoxLayout()
        self.all_day = QCheckBox("All day")
        self.time_edit = QTimeEdit(
            QTime.fromString(entry["time"] or "09:00", "HH:mm"))
        self.time_edit.setDisplayFormat("HH:mm")
        self.all_day.toggled.connect(
            lambda on: self.time_edit.setEnabled(not on))
        self.all_day.setChecked(not entry["time"])
        self.time_edit.setEnabled(bool(entry["time"]))
        row.addWidget(self.all_day)
        row.addWidget(self.time_edit)
        row.addStretch(1)
        form.addRow("Time", row)
        self.color_box = QComboBox()
        for name, hexa in cm.COLORS:
            self.color_box.addItem(icon("mdi.circle", hexa), name, hexa)
        i = self.color_box.findData(entry["color"])
        self.color_box.setCurrentIndex(max(i, 0))
        form.addRow("Colour", self.color_box)
        self.notes_edit = QPlainTextEdit(entry["notes"])
        self.notes_edit.setPlaceholderText("Notes")
        self.notes_edit.setMinimumHeight(110)
        form.addRow("Notes", self.notes_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok
                                   | QDialogButtonBox.Cancel)
        if editing:
            delete = buttons.addButton("Delete", QDialogButtonBox.DestructiveRole)
            delete.setIcon(icon("mdi.delete-outline"))
            delete.clicked.connect(self._delete)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.title_edit.setFocus()
        self.resize(420, self.sizeHint().height())

    def _delete(self):
        self.deleted = True
        self.accept()

    def entry(self):
        return cm.normalise_entry({
            "date": self.date_edit.date().toString(Qt.ISODate),
            "time": "" if self.all_day.isChecked()
            else self.time_edit.time().toString("HH:mm"),
            "title": self.title_edit.text(),
            "notes": self.notes_edit.toPlainText(),
            "color": self.color_box.currentData()})


class _ChipDelegate(QStyledItemDelegate):
    """Paints an entry as a rounded chip in its colour, white text."""

    ROW = 20

    def sizeHint(self, _option, _index):
        return QSize(40, self.ROW)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(option.rect).adjusted(1, 1, -1, -1)
        color = QColor(index.data(Qt.UserRole + 1) or cm.DEFAULT_COLOR)
        if option.state & QStyle.State_Selected:
            color = color.darker(125)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QColor("white"))
        text_rect = rect.adjusted(5, 0, -4, 0).toRect()
        text = option.fontMetrics.elidedText(index.data(Qt.DisplayRole) or "",
                                             Qt.ElideRight, text_rect.width())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        painter.restore()


class _DayList(QListWidget):
    """A day's entries; drags entries out and accepts them from others."""

    def __init__(self, box):
        super().__init__()
        self.box = box
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        self.setFrameShape(QFrame.NoFrame)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.setItemDelegate(_ChipDelegate(self))
        self.setSpacing(1)
        self.setMinimumHeight(0)
        self.setStyleSheet("QListWidget { background: transparent; }")

    def startDrag(self, _actions):
        item = self.currentItem()
        if item is None:
            return
        mime = QMimeData()
        mime.setData(_MIME, str(item.data(Qt.UserRole)).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec_(Qt.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(_MIME):
            event.acceptProposedAction()
        else:
            event.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(_MIME):
            event.ignore()
            return
        event.setDropAction(Qt.CopyAction)   # we redraw; Qt must not delete
        event.accept()
        index = int(bytes(event.mimeData().data(_MIME)).decode() or -1)
        self.box.cal.move_entry(index, self.box.day)

    def mouseDoubleClickEvent(self, event):
        item = self.itemAt(event.pos())
        if item is None:
            self.box.cal.add_entry_dialog(self.box.day)
        else:
            self.box.cal.edit_entry_dialog(item.data(Qt.UserRole))


class _DayBox(QFrame):
    """One day: its number (or weekday + date) and its entries."""

    def __init__(self, cal, day, muted, tall):
        super().__init__()
        self.cal, self.day = cal, day
        is_today = day == cm.today()
        weekend = day.weekday() >= 5
        self.setObjectName("calday")
        bg = "#ffffff" if not weekend else "#f6f8fb"
        if muted:
            bg = "#f3f5f8"
        edge = "#2f6fdb" if day == cal.anchor else _BORDER
        self.setStyleSheet(f"#calday {{ background: {bg}; border: 1px solid "
                           f"{edge}; border-radius: 4px; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 3, 4, 3)
        lay.setSpacing(1)
        head = QLabel()
        text = str(day.day) if not tall else f"{day:%a} {day.day} {day:%b}"
        if day.day == 1 and not tall:
            text = f"{day.day} {day:%b}"
        if is_today:
            head.setText(text)
            head.setStyleSheet("color: white; background: #2f6fdb; "
                               "border-radius: 8px; padding: 0 6px; "
                               "font-weight: 600;")
        else:
            head.setText(text)
            head.setStyleSheet("color: %s; font-weight: %s;" % (
                "#a3acb6" if muted else "#33506b",
                "600" if tall else "500"))
        head.setCursor(Qt.PointingHandCursor)
        head.setToolTip(f"{day:%A %d %B %Y} — double-click the box "
                        "to add an entry")
        head.mousePressEvent = lambda _e: cal.select_day(day)
        hrow = QHBoxLayout()
        hrow.setContentsMargins(0, 0, 0, 0)
        hrow.addWidget(head)
        hrow.addStretch(1)
        lay.addLayout(hrow)
        self.list = _DayList(self)
        self.list.customContextMenuRequested.connect(self._menu)
        for e in cal.entries_on(day):
            index = cal.entries.index(e)
            it = QListWidgetItem(cm.entry_label(e))
            it.setData(Qt.UserRole, index)
            it.setData(Qt.UserRole + 1, e["color"])
            tip = f"{e['time'] or 'All day'} — {e['title'] or '(untitled)'}"
            if e["notes"].strip():
                tip += "\n\n" + e["notes"].strip()
            it.setToolTip(tip)
            self.list.addItem(it)
        lay.addWidget(self.list, 1)
        self.setFixedHeight(300 if tall else 108)

    def mouseDoubleClickEvent(self, _event):
        self.cal.add_entry_dialog(self.day)

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        menu = QMenu(self)
        menu.addAction(icon("mdi.plus"), "Add Entry…",
                       lambda: self.cal.add_entry_dialog(self.day))
        if item is not None:
            index = item.data(Qt.UserRole)
            menu.addAction(icon("mdi.pencil-outline"), "Edit Entry…",
                           lambda: self.cal.edit_entry_dialog(index))
            menu.addAction(icon("mdi.content-copy"), "Duplicate",
                           lambda: self.cal.duplicate_entry(index))
            menu.addAction(icon("mdi.delete-outline"), "Delete",
                           lambda: self.cal.delete_entry(index))
        menu.exec_(self.list.viewport().mapToGlobal(pos))


class CalendarCell(CellWidget):
    """A calendar with month, week, 5-day and 3-day views."""

    CELL_TYPE = "calendar"
    source_edited = pyqtSignal(object, str, str)

    def __init__(self, source=""):
        super().__init__(source)
        self.gutter.setText("cal")
        self.editor.hide()
        self.doc = cm.default_doc()
        self._last = ""
        self._build()
        self.set_source(source)

    # -- state shortcuts --------------------------------------------------------
    @property
    def entries(self):
        return self.doc["entries"]

    @property
    def cal_view(self):
        return self.doc["view"]

    @property
    def anchor(self):
        return cm.parse_date(self.doc["date"])

    def entries_on(self, day):
        return cm.entries_on(self.entries, day)

    # -- UI ---------------------------------------------------------------------
    def _build(self):
        card = QFrame()
        card.setObjectName("cal_card")
        card.setStyleSheet(f"#cal_card {{ border: 1px solid {_BORDER}; "
                           "border-radius: 6px; background: #fbfcfe; }")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 6, 8, 8)
        head = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(icon("mdi.calendar-month-outline",
                            "#33506b").pixmap(22, 22))
        head.addWidget(mark)
        for tip, arrow, slot in (("Previous", "‹", self.go_prev),
                                 ("Next", "›", self.go_next)):
            b = QPushButton(arrow)
            b.setStyleSheet("font-size: 18px; font-weight: 600;")
            b.setToolTip(tip)
            b.setFixedWidth(34)
            b.clicked.connect(slot)
            head.addWidget(b)
        today_btn = QPushButton("Today")
        today_btn.clicked.connect(self.go_today)
        head.addWidget(today_btn)
        self.heading = QLabel("")
        self.heading.setStyleSheet("font-weight: 600; font-size: 15px; "
                                   "padding-left: 6px;")
        head.addWidget(self.heading)
        head.addStretch(1)
        self.view_buttons = QButtonGroup(self)
        self.view_buttons.setExclusive(True)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        for key, label, _n in cm.VIEWS:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setProperty("view_key", key)
            b.setStyleSheet("QPushButton { padding: 3px 10px; } "
                            "QPushButton:checked { background: #2f6fdb; "
                            "color: white; border-color: #2f6fdb; }")
            self.view_buttons.addButton(b)
            seg.addWidget(b)
        self.view_buttons.buttonClicked.connect(
            lambda b: self.set_view(b.property("view_key")))
        head.addLayout(seg)
        add = QPushButton("Add Entry")
        add.setIcon(icon("mdi.plus"))
        add.setToolTip("Add an entry on the selected day")
        add.clicked.connect(lambda: self.add_entry_dialog(self.anchor))
        head.addWidget(add)
        lay.addLayout(head)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setSpacing(3)
        lay.addWidget(self.grid_host)
        self.hint = QLabel("Double-click a day to add an entry · drag an "
                           "entry to move it · right-click for more")
        self.hint.setStyleSheet("color: #8a939c;")
        lay.addWidget(self.hint)
        self.column.addWidget(card)

    def _clear_grid(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        for c in range(7):
            self.grid.setColumnStretch(c, 0)
        for r in range(8):
            self.grid.setRowStretch(r, 0)

    def _draw(self):
        """Redraw the heading, view buttons and day boxes."""
        view, anchor, ws = self.cal_view, self.anchor, self.doc["week_start"]
        self.heading.setText(cm.title_for(view, anchor, ws))
        for b in self.view_buttons.buttons():
            b.setChecked(b.property("view_key") == view)
        self._clear_grid()
        days = cm.days_for(view, anchor, ws)
        if view == "month":
            for c, name in enumerate(cm.weekday_names(ws)):
                lab = QLabel(name)
                lab.setAlignment(Qt.AlignCenter)
                lab.setStyleSheet("color: #5b6670; font-weight: 600;")
                self.grid.addWidget(lab, 0, c)
                self.grid.setColumnStretch(c, 1)
            for i, day in enumerate(days):
                box = _DayBox(self, day, day.month != anchor.month, False)
                self.grid.addWidget(box, 1 + i // 7, i % 7)
        else:
            for c, day in enumerate(days):
                self.grid.addWidget(_DayBox(self, day, False, True), 0, c)
                self.grid.setColumnStretch(c, 1)
        n = len(self.entries)
        self.summary.setText(self._summary_line())
        self.hint.setToolTip(f"{n} entr{'y' if n == 1 else 'ies'} in this "
                             "calendar")

    def _summary_line(self):
        n = len(self.entries)
        return (f"Calendar — {cm.title_for(self.cal_view, self.anchor)}, "
                f"{n} entr{'y' if n == 1 else 'ies'}")

    # -- navigation (saved, not undo steps) -------------------------------------
    def _navigate(self, **changes):
        self.doc.update(changes)
        self._draw()
        self._last = self.source()
        self.content_changed.emit()

    def set_view(self, view):
        if view in cm.VIEW_KEYS:
            self._navigate(view=view)

    def go_prev(self):
        self._navigate(date=cm.step(self.cal_view, self.anchor, -1)
                       .isoformat())

    def go_next(self):
        self._navigate(date=cm.step(self.cal_view, self.anchor, 1)
                       .isoformat())

    def go_today(self):
        self._navigate(date=cm.today().isoformat())

    def select_day(self, day):
        self._navigate(date=day.isoformat())

    # -- entry edits (undoable) -------------------------------------------------
    def _commit(self):
        self.doc["entries"] = cm.sort_entries(self.entries)
        self._draw()
        new = self.source()
        if new != self._last:
            old, self._last = self._last, new
            self.source_edited.emit(self, old, new)
            self.content_changed.emit()

    def add_entry(self, day, title="", time="", notes="", color=None):
        """Add an entry (no dialog); returns its normalised dict."""
        if isinstance(day, str):
            day = cm.parse_date(day)
        entry = cm.normalise_entry({"date": day.isoformat(), "time": time,
                                    "title": title, "notes": notes,
                                    "color": color or cm.DEFAULT_COLOR})
        self.entries.append(entry)
        self._commit()
        return entry

    def update_entry(self, index, **values):
        if not 0 <= index < len(self.entries):
            return
        merged = dict(self.entries[index], **values)
        entry = cm.normalise_entry(merged)
        if entry:
            self.entries[index] = entry
            self._commit()

    def delete_entry(self, index):
        if 0 <= index < len(self.entries):
            del self.entries[index]
            self._commit()

    def duplicate_entry(self, index):
        if 0 <= index < len(self.entries):
            self.entries.append(dict(self.entries[index]))
            self._commit()

    def move_entry(self, index, day):
        if 0 <= index < len(self.entries) and \
                self.entries[index]["date"] != day.isoformat():
            self.update_entry(index, date=day.isoformat())

    def add_entry_dialog(self, day=None):
        day = day or self.anchor
        blank = cm.normalise_entry({"date": day.isoformat()})
        dlg = _EntryDialog(blank, self.window())
        if dlg.exec_() == QDialog.Accepted:
            entry = dlg.entry()
            if entry and (entry["title"] or entry["notes"].strip()):
                self.entries.append(entry)
                self._commit()

    def edit_entry_dialog(self, index):
        if not 0 <= index < len(self.entries):
            return
        dlg = _EntryDialog(self.entries[index], self.window(), editing=True)
        if dlg.exec_() != QDialog.Accepted:
            return
        if dlg.deleted:
            self.delete_entry(index)
            return
        entry = dlg.entry()
        if entry:
            self.entries[index] = entry
            self._commit()

    def add_row(self):
        self.add_entry_dialog()

    # -- CellWidget API ---------------------------------------------------------
    def source(self) -> str:
        return json.dumps(self.doc)

    def set_source(self, text: str):
        try:
            raw = json.loads(text) if (text or "").strip() else {}
        except (ValueError, TypeError):
            raw = {}
        self.doc = cm.normalise(raw)
        self._draw()
        self._last = self.source()

    def execute(self, kernel):
        self._draw()

    def set_collapsed(self, on: bool):
        super().set_collapsed(on)
        if self.summary.isVisible():
            self.summary.setText(self._summary_line())

    def to_markdown(self) -> str:
        return cm.to_markdown(self.doc)

    def ai_summary(self) -> str:
        return ("(Calendar cell — dated entries; edit them in the notebook, "
                "not here)\n" + cm.summary_text(self.doc))

    def focus_editor(self):
        self.grid_host.setFocus()


CELL_CLASSES["calendar"] = CalendarCell
