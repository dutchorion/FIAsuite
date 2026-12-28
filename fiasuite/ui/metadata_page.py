"""The metadata tool's own page: cards with what a photographer reads at a glance, above every tag in tabs. Laid out like
Medatata; what it shows is worked out in fiasuite/metaview.py."""
from __future__ import annotations

import html

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QPushButton,
                               QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import metaview
from ..core import INFO, SEVERITY_ORDER, Evidence, Result
from ..metaview import Tag
from . import theme
from .viewer import to_pixmap
from .wrap import WrapDelegate

GROUP_COLORS = {"File": "#64748b", "EXIF": "#818cf8", "MakerNotes": "#f59e0b", "XMP": "#22d3ee", "IPTC": "#f472b6",
                "ICC_Profile": "#a78bfa", "Composite": "#4ade80"}
OTHER_COLOR = "#6b7280"
KIND_COLORS = {"capture": "#4ade80", "opened": "#22d3ee", "saved": "#6f8cf0", "conversion": "#f59e0b", "modified": "#f472b6",
               "metadata": "#f472b6", "file": "#94a3b8"}
# heading colour per camera brand, as its own menus have it; Canon colours its AF and set-up tabs differently
BRAND_COLORS = {"sony": "#f07800", "fujifilm": "#e8e8e8", "canon": "#e3263b", "nikon": "#ffcc00", "panasonic": "#3ab0f0",
                "leica": "#e20612", "other": "#8da4ef"}
CANON_COLORS = {"af": "#a56be0", "setup": "#d9a400", "other": "#3fae52"}
LONG = 400                      # characters of a value shown until it is double-clicked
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

    def paintEvent(self, event):
        if self.pixmap:
            p = QPainter(self)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            size = self.pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
            p.drawPixmap(QRect(QPoint((self.width() - size.width()) // 2, 0), size), self.pixmap)


class Histogram(QWidget):
    """Luminance, or the three channels."""

    def __init__(self, bgr: np.ndarray):
        super().__init__()
        self.setFixedHeight(64)
        step = max(1, max(bgr.shape[:2]) // 1500)
        small = np.ascontiguousarray(bgr[::step, ::step])
        hist = lambda channel: cv2.GaussianBlur(cv2.calcHist([channel], [0], None, [256], [0, 256]), (1, 5), 0).ravel()
        self.luma = [("#6f8cf0", hist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)))]
        self.channels = [(c, hist(small[:, :, i].copy())) for i, c in ((2, "#e5484d"), (1, "#30a46c"), (0, "#3b82f6"))]
        self.rgb = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.RAISED))
        curves = self.channels if self.rgb else self.luma
        # one bar of clipped sky or black border must not flatten the rest: scale to the inner values
        top = max(float(np.max(v[2:-2])) for _, v in curves) or 1.0
        w, h = self.width(), self.height()
        for color, values in curves:
            points = [QPointF(i * w / 255, h - min(float(v) / top, 1.0) * (h - 4)) for i, v in enumerate(values)]
            if not self.rgb:
                fill = QColor(color)
                fill.setAlpha(90)
                p.setPen(Qt.NoPen)
                p.setBrush(fill)
                p.drawPolygon(QPolygonF([QPointF(0, h), *points, QPointF(w, h)]))
            p.setPen(QPen(QColor(color), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(points))


class TagTable(QTableWidget):
    """Tag names and values at full height: the page scrolls, not the table. Cells can be selected and copied."""

    def __init__(self, tags: list[Tag]):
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
        seen: dict[tuple, int] = {}
        for row, t in enumerate(tags):
            repeat = seen[t.g1, t.name] = seen.get((t.g1, t.name), 0) + 1
            name = QTableWidgetItem(t.desc + (f" ({repeat})" if repeat > 1 else ""))
            name.setForeground(QColor(theme.MUTED))
            name.setToolTip(f"{t.g1}:{t.name}" + (f"\nraw value: {t.num[:LONG]}" if t.num not in (None, t.val) else ""))
            shown = t.val if len(t.val) <= LONG else f"{t.val[:LONG]} ... (double-click for all {len(t.val):,} characters)"
            value = QTableWidgetItem(shown)
            value.setFont(mono)
            self.setItem(row, 0, name)
            self.setItem(row, 1, value)
        self.cellDoubleClicked.connect(self._expand)

    def _expand(self, row: int, _column: int):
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

    def __init__(self, group: str, subgroups: list[str], tags: list[Tag], is_open: bool, on_toggle=None):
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
        if is_open and tags:
            lay.addWidget(TagTable(tags))


class MetadataPage(QScrollArea):
    tool_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(STYLE)
        self.tab = "all"                                    # carries over to the next image
        self.closed: set[str] = set()                       # groups folded in under All data
        self.tags: list[Tag] = []
        self.groups: list = []
        self.history: list[dict] = []
        self.findings: list = []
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
        self.left.layout().addWidget(self.picture)
        self.left.layout().addStretch(1)
        self.second = QVBoxLayout()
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
    def show_result(self, ev: Evidence, res: Result, thumbnail: Result | None):
        self.tags = ev.cache.get("meta_tags", [])
        self.history = ev.cache.get("meta_history", [])
        self.groups = metaview.groups(self.tags)
        self.findings = sorted(res.findings, key=lambda f: -SEVERITY_ORDER[f.severity])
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
        histogram, card = Histogram(ev.bgr), Card("Histogram")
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
                self.second.addWidget(card)
        self._refresh()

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
        flagged = [f for f in self.findings if f.severity != INFO]
        fixed = {"camera": self._camera, "timeline": self._timeline, "all": lambda: self._all(shown), "checks": self._checks}
        tab = self.tab if self.tab in fixed or any(g[0] == self.tab for g in shown) else "all"

        clear(self.group_tabs)
        clear(self.view_tabs)
        for group, _, tags in shown:
            self.group_tabs.addWidget(self._tab_button(group, group, str(len(tags)), group == tab, GROUP_COLORS.get(group, OTHER_COLOR)))
        for key, title, count in (("camera", "Camera", ""), ("timeline", "Timeline", ""), ("all", "All data", str(found)),
                                  ("checks", "Checks", str(len(flagged) or ""))):
            button = self._tab_button(key, title, count, key == tab)
            if key == "checks" and flagged:
                button.setStyleSheet(f"color: {theme.SEVERITY_COLORS[flagged[0].severity]};")
            self.view_tabs.addWidget(button)

        clear(self.panel)
        if tab in fixed:
            fixed[tab]()
        else:
            group, subs, tags = next(g for g in shown if g[0] == tab)
            self.panel.addWidget(GroupCard(group, subs, tags, True) if tags else self._note(f"No tag in {group} matches the filter."))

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
            self.panel.addWidget(GroupCard(group, subs, tags, bool(self.needle) or group not in self.closed,
                                           lambda _=False, g=group: self._fold(self.closed ^ {g})))
        if not rows:
            self.panel.addWidget(self._note("No tag matches the filter." if self.needle else "No metadata in this file."))

    def _fold(self, closed: set[str]):
        self.closed = closed
        self._refresh()

    def _checks(self):
        rows = [f for f in self.findings if self.needle in f"{f.title} {f.detail}".lower()]
        for f in rows:
            card = Card()
            card.setStyleSheet(f"QFrame#metacard {{ border-left: 4px solid {theme.SEVERITY_COLORS[f.severity]}; }}")
            card.body.addWidget(label(f'<b style="color:{theme.SEVERITY_COLORS[f.severity]}">{html.escape(f.title)}</b>'
                                      + (f"<br>{rich(f.detail)}" if f.detail else "")))
            self.panel.addWidget(card)
        if not rows:
            self.panel.addWidget(self._note("No finding matches the filter." if self.needle else "The metadata rules found nothing."))

    def _camera(self):
        cam = metaview.camera(self.tags)
        accent = BRAND_COLORS[cam.brand]
        display = Card()
        display.body.addWidget(label(f'<b style="color:{accent}">{html.escape(cam.name.upper())}</b>'
                                     f'<span style="color:{theme.MUTED}"> &nbsp; {html.escape(cam.model)}</span>'))
        if cam.main:
            display.body.addWidget(label("&nbsp;&nbsp; ".join(f'<span style="font-size:17pt; font-weight:600">{html.escape(m)}</span>'
                                                              for m in cam.main)))
        display.body.addLayout(self._flow([label(f'<span style="color:{theme.MUTED}">{html.escape(k)}</span> {html.escape(v)}',
                                                 "chip", wrap=False) for k, v in cam.chips]))
        if not cam.maker_notes and cam.brand != "other":
            display.body.addWidget(self._note("No maker notes in this file (editing software often drops them): only the general "
                                              "EXIF settings are known."))
        self.panel.addWidget(display)
        grid = QGridLayout()
        grid.setSpacing(10)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        n = 0
        for sid, title, rows in cam.sections:
            rows = [r for r in rows if self.needle in " ".join(r).lower()]
            if not rows:
                continue
            card = Card()
            color = CANON_COLORS.get(sid, accent) if cam.brand == "canon" else accent
            card.body.addWidget(label(f'<b style="color:{color}">{html.escape(title.upper())}</b>'))
            lines = QGridLayout()
            lines.setVerticalSpacing(5)
            lines.setColumnStretch(0, 1)
            lines.setColumnStretch(1, 1)
            for i, (name, value, tag) in enumerate(rows):
                left, right = label(html.escape(name)), label(f"<b>{html.escape(value)}</b>")
                right.setAlignment(Qt.AlignRight | Qt.AlignTop)
                left.setAlignment(Qt.AlignTop)
                left.setToolTip(tag)
                right.setToolTip(tag)
                lines.addWidget(left, i, 0)
                lines.addWidget(right, i, 1)
            card.body.addLayout(lines)
            grid.addWidget(card, n // 2, n % 2, Qt.AlignTop)
            n += 1
        self.panel.addLayout(grid)
        self.panel.addWidget(self._note(
            "From the camera's maker notes and EXIF, arranged like the camera's menus. Hover a setting for the ExifTool tag." if n
            else "No setting matches the filter." if self.needle else "No camera settings in this file."))

    def _timeline(self):
        events = metaview.timeline(self.tags, self.history)
        rows = [e for e in events if self.needle in
                f"{e.title} {e.software} {e.note} {e.steps} {e.adjust}".lower()]
        previous = None
        for e in rows:
            if e.when and e.t:
                if previous and (e.t - previous).total_seconds() >= 60:
                    gap = label(f'<i style="color:{theme.MUTED}">{metaview.span((e.t - previous).total_seconds())} later</i>')
                    gap.setContentsMargins(140, 0, 0, 0)
                    self.panel.addWidget(gap)
                previous = e.t
            self.panel.addWidget(self._event(e))
        self.panel.addWidget(self._note(
            "From the dates in the file, Adobe's edit history, Photoshop's history log when it was switched on, and the develop "
            "settings Lightroom or Camera Raw wrote. All of it can be edited, and software that keeps no history leaves only its "
            "last save." if rows else "No step matches the filter." if events else "No dates or edit history in this file."))

    @staticmethod
    def _event(e: metaview.Event) -> QWidget:
        color = KIND_COLORS[e.kind]
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        date, _, time = metaview.show_time(e.when).partition(", ") if e.when else ("", "", "no time")
        when = label(f'<b>{date}</b><br><span style="color:{theme.MUTED}">{time}</span>' if date
                     else f'<span style="color:{theme.MUTED}">{time}</span>', wrap=False)
        when.setFixedWidth(128)
        when.setAlignment(Qt.AlignRight | Qt.AlignTop)
        when.setContentsMargins(0, 10, 0, 0)
        row.addWidget(when)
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
            parts.append(f"• {html.escape(name)}" + (f" ×{count}" if count > 1 else "")
                         + (f' <span style="color:{theme.MUTED}">{html.escape(" · ".join(details[:6]))}</span>' if details else ""))
        if parts:
            card.body.addWidget(label("<br>".join(parts)))
        if e.adjust:
            card.body.addWidget(label(html.escape(e.adjust_title.upper()), "caps"))
            card.body.addWidget(label("<table cellspacing='0' cellpadding='1'>" + "".join(
                f'<tr><td style="color:{theme.MUTED}; padding-right:16px">{html.escape(k)}</td><td>{html.escape(v)}</td></tr>'
                for k, v in e.adjust) + "</table>"))
        row.addWidget(card, 1)
        return host
