"""The metadata tool's own page: cards with what a photographer reads at a glance, above every tag in tabs. Laid out like
Medatata; what it shows is worked out in fiasuite/metaview.py."""
from __future__ import annotations

import html

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton,
                               QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import metaview
from ..core import ALERT, NOTE, SEVERITY_ORDER, WARN, Evidence, Finding, Result
from ..metaview import Tag
from . import theme
from .viewer import ImageView, to_pixmap
from .wrap import WrapDelegate

GROUP_COLORS = {"File": "#64748b", "EXIF": "#818cf8", "MakerNotes": "#f59e0b", "XMP": "#22d3ee", "IPTC": "#f472b6",
                "ICC_Profile": "#a78bfa", "Composite": "#4ade80"}
OTHER_COLOR = "#6b7280"
KIND_COLORS = {"capture": "#4ade80", "opened": "#22d3ee", "saved": "#6f8cf0", "conversion": "#f59e0b", "modified": "#f472b6",
               "metadata": "#f472b6", "file": "#94a3b8"}
CHECK_COLORS = {**theme.SEVERITY_COLORS, "info": theme.MUTED, NOTE: "#93c5fd", "ok": "#4ade80"}
# each camera's display as its maker styles it: colours of the background, panels, lines, headings, the row under the mouse
# and its text, and what the mode letter and the section headings look like
CAMERA_STYLES = {
    "sony": ("#000", "#121212", "#262626", "#f07800", "#f07800", "#000", "background: #f07800; color: #000", ""),
    "fujifilm": ("#161616", "#161616", "#343434", "#e8e8e8", "#e8e8e8", "#111", "background: #e9e9ea; color: #161616",
                 "background: #262626; color: #fff; border: none"),
    "canon": ("#0b0b0b", "#161616", "#262626", "#e3263b", "#3d3d3d", "#fff", "border: 2px solid #fff; color: #fff",
              "background: #c8102e; color: #fff; border: none"),
    "nikon": ("#050505", "#141414", "#2a2a2a", "#ffcc00", "#ffcc00", "#000", "background: #ffcc00; color: #000", ""),
    "panasonic": ("#0c1118", "#141c27", "#223041", "#3ab0f0", "#1e90d6", "#fff", "background: #e9e9ea; color: #0c1118", ""),
    "leica": ("#000", "#0d0d0d", "#1f1f1f", "#e20612", "#1a1a1a", "#fff", "color: #fff; font-weight: 400",
              "color: #fff; border-bottom: 2px solid #e20612"),
    "other": ("#111214", "#1b1c1f", "#2c2d31", "#4f46e5", "#4f46e5", "#fff", "background: #e9e9ea; color: #111214", ""),
}
CANON_COLORS = {"af": "#7d3cc8", "setup": "#d9a400", "other": "#2a8a3a"}       # its menu tabs differ in colour
DIM = "#8d8f94"
LONG = 400                      # characters of a value shown until it is clicked
WIDE = 980                      # page width from which picture, capture and time stand side by side

STYLE = f"""
QFrame#metacard {{ background: {theme.PANEL}; border: 1px solid {theme.BORDER}; border-radius: 10px; }}
QLabel#caps {{ color: {theme.MUTED}; font-size: 8pt; font-weight: 600; }}
QLabel#pill {{ background: {theme.RAISED}; border-radius: 12px; padding: 4px 10px; font-weight: 600; }}
QLabel#chip {{ border: 1px solid {theme.BORDER}; border-radius: 4px; padding: 3px 8px; }}
QPushButton#tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                   color: {theme.MUTED}; padding: 7px 10px; }}
QPushButton#tab:hover {{ color: {theme.TEXT}; }}
QPushButton#tab:checked {{ color: {theme.TEXT}; border-bottom-color: {theme.ACCENT}; }}
QPushButton#link {{ background: transparent; border: none; color: #8da4ef; padding: 0; }}
QPushButton#grouphead {{ background: transparent; border: none; text-align: left; padding: 8px 12px; font-weight: 600; }}
QTableWidget#tags {{ background: transparent; border: none; border-top: 1px solid {theme.BORDER}; }}
QTableWidget#tags::item {{ padding: 2px 8px; border-bottom: 1px solid {theme.BORDER}; }}
"""


def rich(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


def label(text: str = "", name: str = "", wrap: bool = True) -> QLabel:
    """Rich text the examiner can select and copy."""
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.RichText)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if wrap:
        w.setMinimumWidth(1)
        w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return w


def map_link(tags: list[Tag]) -> str:
    lk = metaview.Lookup(tags)
    lat, lon = lk.num("GPSLatitude", g0="Composite"), lk.num("GPSLongitude", g0="Composite")
    return "" if lat is None or lon is None else f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=15/{lat}/{lon}"


def sentence(f: Finding) -> str:
    """A finding on one line: its title in bold, then the detail."""
    return f"<b>{html.escape(f.title)}{'.' if f.detail and f.title[-1:] not in '.:' else ''}</b> {rich(f.detail)}"


def clear(layout: QLayout) -> None:
    while item := layout.takeAt(0):
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class FlowLayout(QLayout):
    """Left to right, on to the next row when the width is used up."""

    def __init__(self, parent=None, gap: int = 6):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self.gap = gap
        self.items = []

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, i):
        return self.items[i] if 0 <= i < len(self.items) else None

    def takeAt(self, i):
        return self.items.pop(i) if 0 <= i < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self.items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _place(self, rect: QRect, move: bool) -> int:
        x, y, row = rect.x(), rect.y(), 0
        for item in self.items:
            size = item.sizeHint()
            if x > rect.x() and x + size.width() > rect.right() + 1:
                x, y, row = rect.x(), y + row + self.gap, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), size))
            x, row = x + size.width() + self.gap, max(row, size.height())
        return y + row - rect.y()


class Card(QFrame):
    """A rounded panel with a small heading."""

    def __init__(self, title: str = ""):
        super().__init__()
        self.setObjectName("metacard")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(8)
        self.head = QHBoxLayout()
        if title:
            self.head.addWidget(label(html.escape(title.upper()), "caps", wrap=False))
            self.head.addStretch(1)
            self.body.addLayout(self.head)

    def add_lines(self, lines: list[metaview.Line]):
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        grid.setColumnMinimumWidth(0, 72)
        grid.setColumnStretch(1, 1)
        for row, line in enumerate(lines):
            grid.addWidget(label(f'<span style="color:{theme.MUTED}">{html.escape(line.label)}</span>', wrap=False), row, 0, Qt.AlignTop)
            extra = f'<span style="color:{theme.MUTED}"> · {html.escape(line.extra)}</span>' if line.extra else ""
            grid.addWidget(label(f"<b>{html.escape(line.value)}</b>{extra}"), row, 1)
        self.body.addLayout(grid)


class Picture(QWidget):
    """The image at the width of its column."""
    MAX_HEIGHT = 440
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.pixmap = None
        policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def set_image(self, bgr: np.ndarray):
        scale = min(1.0, 1600 / max(bgr.shape[:2]))
        self.pixmap = to_pixmap(cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else bgr)
        self.updateGeometry()
        self.update()

    def heightForWidth(self, width):
        return min(self.MAX_HEIGHT, round(width * self.pixmap.height() / self.pixmap.width())) if self.pixmap else 0

    def sizeHint(self):
        return QSize(320, self.heightForWidth(320))

    def mouseReleaseEvent(self, event):
        self.clicked.emit()

    def paintEvent(self, event):
        if self.pixmap:
            p = QPainter(self)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            size = self.pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
            p.drawPixmap(QRect(QPoint((self.width() - size.width()) // 2, 0), size), self.pixmap)


class Histogram(QWidget):
    """Luminance, or the three channels, in 64 steps that each fill the height."""

    def __init__(self, bgr: np.ndarray):
        super().__init__()
        self.setFixedHeight(64)
        scale = min(1.0, 512 / max(bgr.shape[:2]))
        small = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else np.ascontiguousarray(bgr)
        hist = lambda channel: cv2.calcHist([channel], [0], None, [64], [0, 256]).ravel()
        self.luma = [("#6f8cf0", hist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)))]
        self.channels = [(c, hist(small[:, :, i].copy())) for i, c in ((2, "#dc2626"), (1, "#16a34a"), (0, "#2563eb"))]
        self.rgb = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.RAISED))
        w, h = self.width(), self.height()
        for color, values in self.channels if self.rgb else self.luma:
            points = [QPointF(i * w / 63, h - float(v) / (float(values.max()) or 1.0) * (h - 2)) for i, v in enumerate(values)]
            if not self.rgb:
                fill = QColor(color)
                fill.setAlpha(76)
                p.setPen(Qt.NoPen)
                p.setBrush(fill)
                p.drawPolygon(QPolygonF([QPointF(0, h), *points, QPointF(w, h)]))
            p.setPen(QPen(QColor(color), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(points))


class TagTable(QTableWidget):
    """Tag names and values at full height: the page scrolls, not the table. Cells can be selected and copied. Tags that a
    finding is about carry its colour."""

    def __init__(self, tags: list[Tag], marks: dict[tuple[str, str, str], str]):
        super().__init__(len(tags), 2)
        self.setObjectName("tags")
        self.setItemDelegate(WrapDelegate(self))
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.verticalHeader().hide()
        self.verticalHeader().setMinimumSectionSize(20)
        self.horizontalHeader().hide()
        self.horizontalHeader().setStretchLastSection(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.tags = tags
        self._width = 0
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSizeF(9)
        for row, t in enumerate(tags):
            name = QTableWidgetItem(t.desc)
            name.setForeground(QColor(theme.MUTED))
            name.setToolTip(f"{t.g0}:{t.g1}:{t.name}" + (f"\nraw value: {t.num[:LONG]}" if t.num not in (None, t.val) else ""))
            shown = t.val if len(t.val) <= LONG else f"{t.val[:LONG]}… (click to show all {len(t.val):,} characters)"
            value = QTableWidgetItem(shown)
            value.setFont(mono)
            self.setItem(row, 0, name)
            self.setItem(row, 1, value)
            if mark := marks.get((t.g1, t.name, t.val)):
                color = QColor(theme.SEVERITY_COLORS[mark])
                name.setForeground(color)
                value.setForeground(color)
                color.setAlpha(40)
                name.setBackground(color)
                value.setBackground(color)
        self.cellClicked.connect(self._expand)

    def _expand(self, row: int, column: int):
        if column == 1 and self.item(row, 1).text() != self.tags[row].val:
            self.item(row, 1).setText(self.tags[row].val)
            self._fit()

    def _fit(self):
        self.setColumnWidth(0, int(self.width() * 0.36))
        for row in range(self.rowCount()):                   # resizeRowsToContents would leave room for the hidden header
            self.setRowHeight(row, self.sizeHintForRow(row))
        self.setFixedHeight(self.verticalHeader().length() + 2)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.width() != self._width:                     # not for the height it sets itself
            self._width = self.width()
            self._fit()

    def wheelEvent(self, event):
        event.ignore()


class GroupCard(QFrame):
    """One metadata group: a coloured band, its name and its tags."""

    def __init__(self, group: str, subgroups: list[str], tags: list[Tag], marks: dict, is_open: bool, on_toggle=None,
                 extra: QWidget | None = None):
        super().__init__()
        self.setObjectName("metacard")
        color = GROUP_COLORS.get(group, OTHER_COLOR)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 1, 1)
        lay.setSpacing(0)
        hint = " · ".join(x for x in (metaview.GROUP_HINTS.get(group, ""), ", ".join(subgroups) if subgroups != [group] else "") if x)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 12, 0)
        band = QFrame()
        band.setFixedWidth(4)
        band.setStyleSheet(f"background: {color};")
        self.button = QPushButton(group)
        self.button.setObjectName("grouphead")
        self.button.setEnabled(on_toggle is not None)
        self.button.setStyleSheet(f"color: {theme.TEXT};")
        arrow = "" if on_toggle is None else (" ▾" if is_open else " ▸")
        head.addWidget(band)
        head.addWidget(self.button)
        head.addWidget(label(f'<span style="color:{theme.MUTED}">{html.escape(hint)}</span>'), 1)
        head.addWidget(label(f'<span style="color:{theme.MUTED}">{len(tags)}{arrow}</span>', wrap=False))
        if on_toggle is not None:
            self.button.setCursor(Qt.PointingHandCursor)
            self.button.clicked.connect(on_toggle)
        lay.addLayout(head)
        if extra:
            lay.addWidget(extra)
        if is_open and tags:
            lay.addWidget(TagTable(tags, marks))


class SettingRow(QFrame):
    """A line of a camera menu, lit up under the mouse like the menu's own selection."""

    def __init__(self, name: str, value: str, tag: str, line: str, hover: str):
        super().__init__()
        self.setObjectName("setting")
        self.hover = hover
        self.plain = f"QFrame#setting {{ background: transparent; border-bottom: 1px solid {line}; }} QLabel {{ color: #e9e9ea; }}"
        self.setStyleSheet(self.plain)
        self.setToolTip(tag)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 12, 6)
        row.setSpacing(16)
        # lists of AF points have no spaces: let them wrap after a comma
        left, right = label(html.escape(name)), label(f"<b>{html.escape(value).replace(',', ',&#8203;')}</b>")
        left.setAlignment(Qt.AlignTop)
        right.setAlignment(Qt.AlignRight | Qt.AlignTop)
        row.addWidget(left, 1)
        row.addWidget(right, 1)

    def enterEvent(self, event):
        self.setStyleSheet(self.hover)

    def leaveEvent(self, event):
        self.setStyleSheet(self.plain)


class Rail(QWidget):
    """The line beside the timeline, with a dot at each event."""

    def __init__(self, color: str = "", first: bool = False, last: bool = False):
        super().__init__()
        self.color, self.first, self.last = color, first, last
        self.setFixedWidth(20)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dot = 25
        p.fillRect(QRect(9, dot if self.first else 0, 2, (dot if self.last else self.height()) - (dot if self.first else 0)),
                   QColor("#43484e"))
        if self.color:
            p.setPen(QPen(QColor(theme.BG), 3))
            p.setBrush(QColor(self.color))
            p.drawEllipse(QPointF(10, dot), 7, 7)


class MetadataPage(QScrollArea):
    tool_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(STYLE)
        self.tab = "all"                                    # carries over to the next image
        self.closed = {"ICC_Profile"}                       # groups folded in under All data
        self.crs_only = False                               # XMP: only the develop settings that were changed
        self.tags: list[Tag] = []
        self.groups: list = []
        self.history: list[dict] = []
        self.flags = metaview.Flags([], [], {})
        self.wide: bool | None = None

        host = QWidget()
        self.page = QVBoxLayout(host)
        self.page.setContentsMargins(18, 16, 18, 24)
        self.page.setSpacing(12)
        self.cards = QGridLayout()
        self.cards.setSpacing(12)
        self.picture = Picture()
        self.left, self.middle, self.right = (QWidget() for _ in range(3))
        for column in (self.left, self.middle, self.right):
            lay = QVBoxLayout(column)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(12)
        self.picture.setCursor(Qt.PointingHandCursor)
        self.picture.setToolTip("View larger")
        self.picture.clicked.connect(self._larger)
        self.left.layout().addWidget(self.picture)
        self.left.layout().addStretch(1)
        self.second = QHBoxLayout()                         # place and description
        self.second.setSpacing(12)
        self.page.addLayout(self.cards)
        self.page.addLayout(self.second)

        bar = QHBoxLayout()
        self.count = label(wrap=False)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter tags and values")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(self._refresh)
        bar.addWidget(self.count)
        bar.addStretch(1)
        bar.addWidget(self.search, 1)
        self.page.addLayout(bar)
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        left_host, right_host = QWidget(), QWidget()
        self.group_tabs, self.view_tabs = FlowLayout(left_host, gap=0), QHBoxLayout(right_host)
        self.view_tabs.setContentsMargins(0, 0, 0, 0)
        self.view_tabs.setSpacing(0)
        tabs.addWidget(left_host, 1)
        tabs.addWidget(right_host, 0, Qt.AlignTop)
        self.page.addLayout(tabs)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        self.page.addWidget(line)
        self.panel = QVBoxLayout()
        self.panel.setSpacing(10)
        self.page.addLayout(self.panel)
        self.page.addStretch(1)
        self.setWidget(host)
        self._arrange()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        """Three columns when there is room, else the picture above two."""
        wide = self.viewport().width() >= WIDE
        if wide == self.wide:
            return
        self.wide = wide
        for w in (self.left, self.middle, self.right):
            self.cards.removeWidget(w)
        if wide:
            for column, (w, stretch) in enumerate(((self.left, 23), (self.middle, 20), (self.right, 20))):
                self.cards.addWidget(w, 0, column)
                self.cards.setColumnStretch(column, stretch)
        else:
            self.cards.addWidget(self.left, 0, 0, 1, 2)
            self.cards.addWidget(self.middle, 1, 0)
            self.cards.addWidget(self.right, 1, 1)
            for column, stretch in enumerate((1, 1, 0)):
                self.cards.setColumnStretch(column, stretch)

    # ------------------------------------------------------------------ content
    def show_result(self, ev: Evidence, results: dict[str, Result]):
        """results = every tool that has run so far, by id: the Checks tab collects them."""
        thumbnail = results.get("thumbnail")
        self.image = ev.bgr
        self.tags = ev.cache.get("meta_tags", [])
        self.history = ev.cache.get("meta_history", [])
        self.groups = metaview.groups(self.tags)
        self.flags = metaview.flags(self.tags, results)
        self.picture.set_image(ev.bgr)
        cards = metaview.summary(self.tags)
        middle, right = self.middle.layout(), self.right.layout()
        for lay in (middle, right, self.second):
            clear(lay)

        capture = Card("Capture")
        if pills := metaview.pills(self.tags):
            capture.body.addLayout(self._flow([label(html.escape(p), "pill", wrap=False) for p in pills]))
        self._fill(capture, cards["Capture"], "No camera or exposure data.")
        middle.addWidget(capture)
        histogram, card = Histogram(ev.bgr), Card("Histogram (preview)")
        toggle = QPushButton("Luminance")
        toggle.setObjectName("link")
        toggle.setCursor(Qt.PointingHandCursor)

        def switch():
            histogram.rgb = not histogram.rgb
            toggle.setText("RGB" if histogram.rgb else "Luminance")
            histogram.update()
        toggle.clicked.connect(switch)
        card.head.addWidget(toggle)
        card.body.addWidget(histogram)
        middle.addWidget(card)
        middle.addStretch(1)

        for name, empty in (("Time", "No capture date in the file."), ("File and history", "")):
            card = Card(name)
            self._fill(card, cards[name], empty)
            right.addWidget(card)
        if thumbnail and "Thumbnail" in thumbnail.views:
            right.addWidget(self._thumbnail(thumbnail))
        right.addStretch(1)
        for name in ("Place", "Description"):
            if cards[name]:
                card = Card(name)
                card.add_lines(cards[name])
                if name == "Place" and (link := map_link(self.tags)):
                    opener = label(f'<a style="color:#8da4ef" href="{link}">Open in OpenStreetMap</a>')
                    opener.setToolTip("Opens your browser; the coordinates go to openstreetmap.org")
                    opener.setTextInteractionFlags(Qt.TextBrowserInteraction)
                    opener.setOpenExternalLinks(True)
                    card.body.addWidget(opener)
                self.second.addWidget(card, 1, Qt.AlignTop)
        self._refresh()

    def show_checks(self, results: dict[str, Result]):
        """Another tool is done: bring the Checks tab and the coloured tags up to date."""
        flags = metaview.flags(self.tags, results)
        if flags != self.flags:
            self.flags = flags
            self._refresh()

    def _larger(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Preview")
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        view = ImageView()
        view.set_images(self.image)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(view)
        dialog.showMaximized()

    @staticmethod
    def _fill(card: Card, lines: list[metaview.Line], empty: str):
        if lines:
            card.add_lines(lines)
        else:
            card.body.addWidget(label(f'<span style="color:{theme.MUTED}">{empty}</span>'))

    @staticmethod
    def _flow(widgets: list[QWidget], gap: int = 6) -> FlowLayout:
        flow = FlowLayout(gap=gap)
        for w in widgets:
            flow.addWidget(w)
        return flow

    def _thumbnail(self, res: Result) -> Card:
        card = Card("Embedded thumbnail")
        picture = Picture()
        picture.MAX_HEIGHT = 110
        picture.set_image(res.views["Thumbnail"])
        card.body.addWidget(picture)
        worst = max(res.findings, key=lambda f: SEVERITY_ORDER[f.severity])
        link = QPushButton(worst.title)
        link.setObjectName("link")
        link.setCursor(Qt.PointingHandCursor)
        link.setToolTip("Open the embedded thumbnail tool")
        if worst.severity in (WARN, ALERT):
            link.setStyleSheet(f"color: {theme.SEVERITY_COLORS[worst.severity]}; font-weight: 600;")
        link.clicked.connect(lambda: self.tool_requested.emit("thumbnail"))
        card.body.addWidget(link, 0, Qt.AlignLeft)
        return card

    # ------------------------------------------------------------------ tabs
    def _open(self, tab: str):
        self.tab = tab
        self._refresh()

    def _refresh(self):
        """Rebuild the tab row and the open tab, for the filter as it is now."""
        needle = self.search.text().strip().lower()
        self.needle = needle
        shown = [(g, subs, [t for t in tags if needle in f"{t.g1}:{t.name} {t.desc} {t.val}".lower()]) for g, subs, tags in self.groups]
        total, found = sum(len(g[2]) for g in self.groups), sum(len(g[2]) for g in shown)
        filled = sum(bool(g[2]) for g in shown)
        number = f"{found} of {total}" if needle else str(total)
        self.count.setText(f'<b>Metadata</b> &nbsp;<span style="color:{theme.MUTED}">{number} tags in {filled} group{"s" if filled != 1 else ""}</span>')
        self.sections = [(title, items) for title, found_ in self.flags.sections if (items := self._matching(found_))]
        self.other = self._matching(self.flags.other)
        flagged = [f for _, items in self.sections for f in items]
        checks = len(flagged) + (len(self.other) if needle else 0)
        fixed = {"camera": self._camera, "timeline": self._timeline, "all": lambda: self._all(shown), "checks": self._checks}
        tab = self.tab if self.tab in fixed or any(g[0] == self.tab for g in shown) else "all"

        clear(self.group_tabs)
        clear(self.view_tabs)
        for group, _, tags in shown:
            button = self._tab_button(group, group, str(len(tags)), group == tab, GROUP_COLORS.get(group, OTHER_COLOR))
            if needle and not tags:
                button.setStyleSheet("color: #5a5d66;")
            self.group_tabs.addWidget(button)
        for key, title, count in (("camera", "Camera", ""), ("timeline", "Timeline", ""), ("all", "All data", str(found)),
                                  ("checks", "Checks", str(checks or ""))):
            button = self._tab_button(key, title, count, key == tab)
            if key == "checks" and flagged and not needle:
                button.setStyleSheet(f"color: {theme.SEVERITY_COLORS[ALERT if any(f.severity == ALERT for f in flagged) else WARN]};")
            self.view_tabs.addWidget(button)

        clear(self.panel)
        if tab in fixed:
            fixed[tab]()
        else:
            self._group(*next(g for g in shown if g[0] == tab))

    def _matching(self, findings: list[Finding]) -> list[Finding]:
        return [f for f in findings if self.needle in f"{f.title} {f.detail}".lower()]

    def _group(self, group: str, subs: list[str], tags: list[Tag]):
        extra, empty = None, f"No tag in {group} matches “{self.search.text().strip()}”."
        develop = [t for t in self.tags if t.g1 == metaview.CRS] if group == "XMP" else []
        if develop:
            changed = metaview.develop_changes(self.tags)
            extra = QCheckBox(f"Only Camera Raw / Lightroom settings changed from their defaults ({len(changed)} of {len(develop)})")
            extra.setStyleSheet("QCheckBox { background: transparent; padding: 6px 12px 10px; }")
            extra.setChecked(self.crs_only)
            extra.toggled.connect(self._only_changed)
            if self.crs_only:
                tags = [t for t in tags if any(t is c for c in changed)]
                if not self.needle:
                    empty = "Every Camera Raw setting is at its default: the image was not developed beyond that."
        self.panel.addWidget(GroupCard(group, subs, tags, self.flags.marks, True, extra=extra))
        if not tags:
            self.panel.addWidget(self._note(empty))

    def _only_changed(self, on: bool):
        self.crs_only = on
        self._refresh()

    def _tab_button(self, key: str, title: str, count: str, current: bool, color: str = "") -> QPushButton:
        from .main import dot                               # main imports this module
        button = QPushButton(f"{title}  {count}".strip())
        button.setObjectName("tab")
        button.setCheckable(True)
        button.setChecked(current)
        button.setCursor(Qt.PointingHandCursor)
        if color:
            button.setIcon(dot(color))
        button.clicked.connect(lambda: self._open(key))
        return button

    @staticmethod
    def _note(text: str) -> QLabel:
        return label(f'<span style="color:{theme.MUTED}">{html.escape(text)}</span>')

    def _all(self, shown: list):
        row = QHBoxLayout()
        row.addStretch(1)
        for text, closed in (("Expand all", set()), ("Collapse all", {g[0] for g in self.groups})):
            button = QPushButton(text)
            button.clicked.connect(lambda _=False, c=closed: self._fold(set(c)))
            row.addWidget(button)
        self.panel.addLayout(row)
        rows = [g for g in shown if g[2]]
        for group, subs, tags in rows:
            self.panel.addWidget(GroupCard(group, subs, tags, self.flags.marks, bool(self.needle) or group not in self.closed,
                                           lambda _=False, g=group: self._fold(self.closed ^ {g})))
        if not rows:
            self.panel.addWidget(self._note(f"No tag matches “{self.search.text().strip()}”." if self.needle else "No metadata in this file."))

    def _fold(self, closed: set[str]):
        self.closed = closed
        self._refresh()

    def _checks(self):
        """Every tool's findings in orange and red, then the notes that point to no change."""
        card = Card()

        def add(title: str, findings: list[Finding], count: str = ""):
            card.body.addWidget(label(f"{html.escape(title.upper())} &nbsp;{count}", "caps"))
            for f in findings:
                color = QColor(CHECK_COLORS[f.severity])
                line = label(sentence(f))
                line.setStyleSheet(f"color: {color.name()}; background: rgba({color.red()}, {color.green()}, {color.blue()}, 34); "
                                   "border-radius: 6px; padding: 8px 12px;")
                card.body.addWidget(line)

        for title, findings in self.sections:
            worst = ALERT if any(f.severity == ALERT for f in findings) else WARN
            add(title, findings, f'<b style="color:{theme.SEVERITY_COLORS[worst]}">{len(findings)}</b>')
        if not self.sections:
            card.body.addWidget(self._note("No finding matches the filter." if self.needle else
                                           "Nothing points to generative AI, manipulation or alteration."))
        if self.other:
            add("Other notes", self.other)
        self.panel.addWidget(card)

    def _camera(self):
        cam = metaview.camera(self.tags)
        bg, panel, line, accent, hover, hover_text, mode_style, head_style = CAMERA_STYLES[cam.brand]
        lcd = QFrame()
        lcd.setObjectName("lcd")
        lcd.setStyleSheet(f"""
            QFrame#lcd {{ background: {bg}; border: 6px solid #050506; border-radius: 14px; }}
            QFrame#display, QFrame#cell {{ background: {panel}; border-radius: 6px; }}
            QFrame#cell {{ border: 1px solid {line}; }}
            QFrame#sechead {{ border-bottom: 2px solid {line}; color: {accent}; {head_style}; }}
            QLabel {{ color: #e9e9ea; }}
            QLabel#sectitle {{ color: {accent}; font-size: 9pt; font-weight: 700; {head_style.split("border")[0]} }}
            QLabel#mode {{ font-size: 15pt; font-weight: 800; padding: 0 8px; border-radius: 4px; {mode_style}; }}
            QLabel#chip {{ border: 1px solid {line}; }}
            QLabel#tile {{ background: #262626; padding: 8px 10px; }}""")
        body = QVBoxLayout(lcd)
        body.setContentsMargins(14, 12, 14, 14)
        body.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(label(f'<b style="color:{accent}">{html.escape(cam.name.upper())}</b>', wrap=False))
        top.addStretch(1)
        top.addWidget(label(f'<span style="color:{DIM}">{html.escape(cam.model.upper())}</span>', wrap=False))
        body.addLayout(top)

        display = QFrame()
        display.setObjectName("display")
        info = QVBoxLayout(display)
        info.setContentsMargins(14, 10, 14, 10)
        info.setSpacing(10)
        main = QHBoxLayout()
        main.setSpacing(18)
        if cam.mode:
            main.addWidget(label(html.escape(cam.mode), "mode", wrap=False), 0, Qt.AlignVCenter)
        weight = 300 if cam.brand == "leica" else 600
        big = lambda text: f'<span style="font-size:19pt; font-weight:{weight}">{html.escape(text)}</span>'
        small = lambda text: f'<span style="font-size:8pt; color:{DIM}">{text}&nbsp;</span>'
        values = [big(cam.shutter)] if cam.shutter else []
        if cam.aperture:
            values.append(big(f"F{cam.aperture}"))
        values.append(small("EV") + f'<span style="font-size:13pt">{html.escape(cam.ev)}</span>')
        if cam.iso:
            values.append(small("ISO") + big(cam.iso))
        main.addWidget(label("&nbsp;&nbsp;&nbsp;&nbsp; ".join(values)), 1)
        info.addLayout(main)
        tiles = cam.brand == "fujifilm"                     # its Q menu
        chips = [label(f'<span style="font-size:8pt; color:{DIM}">{html.escape(k.upper())}</span>{"<br>" if tiles else "&nbsp; "}'
                       f"{html.escape(v)}", "tile" if tiles else "chip", wrap=False) for k, v in cam.chips]
        if tiles:
            for chip in chips:
                chip.setMinimumWidth(150)
        if chips:
            info.addLayout(self._flow(chips, gap=3 if tiles else 6))
        body.addWidget(display)
        if not cam.maker_notes and cam.brand != "other":
            body.addWidget(self._note("No maker notes in this file (editing software often drops them): only the general EXIF "
                                      "settings are known."))
        grid = QGridLayout()
        grid.setSpacing(10)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        lit = (f"QFrame#setting {{ background: {hover}; border-bottom: 1px solid {line}; "
               f"{'border-left: 3px solid #e20612;' if cam.brand == 'leica' else ''} }} QLabel {{ color: {hover_text}; }}")
        n = 0
        for section in cam.sections:
            rows = [r for r in section.rows if self.needle in " ".join(r).lower()]
            if not rows:
                continue
            cell, head = QFrame(), QFrame()
            cell.setObjectName("cell")
            head.setObjectName("sechead")
            if cam.brand == "canon" and section.id in CANON_COLORS:
                head.setStyleSheet(f"QFrame#sechead, QLabel#sectitle {{ background: {CANON_COLORS[section.id]}; }}")
            title = QHBoxLayout(head)
            title.setContentsMargins(12, 7, 12, 6)
            title.setSpacing(6)
            icon = label(html.escape(section.icon), "sectitle", wrap=False)
            icon.setMinimumWidth(28)
            icon.setAlignment(Qt.AlignCenter)
            title.addWidget(icon)
            title.addWidget(label(html.escape(section.title.upper()), "sectitle"), 1)
            lines = QVBoxLayout(cell)
            lines.setContentsMargins(1, 1, 1, 1)
            lines.setSpacing(0)
            lines.addWidget(head)
            for name, value, tag in rows:
                lines.addWidget(SettingRow(name, value, tag, line, lit))
            lines.addStretch(1)
            grid.addWidget(cell, n // 2, n % 2)
            n += 1
        body.addLayout(grid)
        if not n:
            body.addWidget(self._note(f"No setting matches “{self.search.text().strip()}”." if self.needle
                                      else "No camera settings in this file."))
        self.panel.addWidget(lcd)
        self.panel.addWidget(self._note(f"From the camera’s maker notes and EXIF, arranged like the "
                                        f"{'camera’s' if cam.name == 'Camera' else cam.name} menus. Hover a setting for the ExifTool tag."))

    def _timeline(self):
        events = metaview.timeline([t for _, _, tags in self.groups for t in tags], self.history)
        rows = [e for e in events if self.needle in e.words()]
        lines = QVBoxLayout()
        lines.setSpacing(0)
        previous = None
        for i, e in enumerate(rows):
            if e.t:
                if e.when and previous and (e.t - previous).total_seconds() >= 60:
                    host, row = self._beside(Rail(), "")
                    row.addWidget(label(f'<i style="color:{theme.MUTED}">{metaview.gap((e.t - previous).total_seconds())}</i>'), 1)
                    lines.addWidget(host)
                previous = e.t
            lines.addWidget(self._event(e, i == 0, i == len(rows) - 1))
        self.panel.addLayout(lines)
        self.panel.addWidget(self._note(
            "From the dates in the file, Adobe’s edit history (xmpMM), Photoshop’s history log when it was switched on, and the "
            "develop settings Lightroom or Camera Raw wrote. Software that keeps no history leaves only its last save." if rows
            else f"No step matches “{self.search.text().strip()}”." if events else "No dates or edit history in this file."))

    @staticmethod
    def _beside(rail: Rail, when: str) -> tuple[QWidget, QHBoxLayout]:
        """A row of the timeline: the time, the line, and room for the rest."""
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        time = label(when, wrap=False)
        time.setFixedWidth(118)
        time.setAlignment(Qt.AlignRight | Qt.AlignTop)
        time.setContentsMargins(0, 14, 0, 0)
        row.addWidget(time)
        row.addWidget(rail)
        return host, row

    def _event(self, e: metaview.Event, first: bool, last: bool) -> QWidget:
        color = KIND_COLORS[e.kind]
        date, _, time = metaview.show_time(e.when).partition(", ") if e.when else ("", "", "no time")
        host, row = self._beside(Rail(color, first, last), (f"<b>{date}</b><br>" if date else "")
                                 + f'<span style="color:{theme.MUTED}">{time}</span>')
        card = Card()
        card.setStyleSheet(f"QFrame#metacard {{ border-left: 4px solid {color}; }}")
        head = QHBoxLayout()
        head.addWidget(label(f"<b>{html.escape(e.title)}</b>"), 1)
        head.addWidget(label(f'<span style="color:{color}">{e.kind.upper()}</span>', "caps", wrap=False))
        card.body.addLayout(head)
        parts = [html.escape(e.software)] if e.software else []
        if e.note:
            parts.append(f'<span style="color:{theme.MUTED}">{html.escape(e.note)}</span>')
        for name, count, details in e.steps:
            parts.append(html.escape(name) + (f' <span style="color:{theme.MUTED}">×{count}</span>' if count > 1 else "")
                         + (f' &nbsp;<span style="color:{theme.MUTED}">{html.escape(" · ".join(details[:6]))}</span>' if details else ""))
        if parts:
            card.body.addWidget(label("<br>".join(parts)))
        if e.adjust:
            table = lambda rows: "<table cellspacing='0' cellpadding='1'>" + "".join(
                f'<tr><td style="color:{theme.MUTED}; padding-right:16px">{html.escape(k)}</td><td>{html.escape(v)}</td></tr>'
                for k, v in rows) + "</table>"
            shown = label(table(e.adjust[:8]))
            card.body.addWidget(label(html.escape(e.adjust_title.upper()), "caps"))
            card.body.addWidget(shown)
            if len(e.adjust) > 8:
                more = QPushButton(f"all {len(e.adjust)}")
                more.setObjectName("link")
                more.setCursor(Qt.PointingHandCursor)
                more.clicked.connect(lambda: (shown.setText(table(e.adjust)), more.hide()))
                card.body.addWidget(more, 0, Qt.AlignLeft)
        holder = QVBoxLayout()
        holder.setContentsMargins(0, 5, 0, 5)
        holder.addWidget(card)
        row.addLayout(holder, 1)
        return host
