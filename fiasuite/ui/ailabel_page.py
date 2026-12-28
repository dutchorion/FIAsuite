"""The Generative AI tool's own page: was generative AI involved, where a label will show, and what in the file says so.
Laid out like Medatata; the rules are in fiasuite/ailabel.py."""
from __future__ import annotations

import html
import webbrowser

from PySide6.QtCore import QPointF, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ..ailabel import PLATFORM_VERDICT
from ..core import ALERT, WARN
from . import theme
from .metadata_page import CHECK_COLORS, STYLE, Card, FlowLayout, clear, label, rich

SYNTHID_URL = "https://synthid.com/"             # Google's SynthID Detector, a web page with no API
DETECTORS = [("SynthID", SYNTHID_URL, "Google's SynthID Detector: finds the invisible watermark in pixels made by the AI of Google, "
                                      "OpenAI, NVIDIA and Kakao"),
             ("Sightengine", "https://sightengine.com/detect-ai-generated-images", "Sightengine's AI image detector: judges the pixels")]
READ_BY = {"shows": ALERT, "likely": ALERT, "possible": WARN}
WIDE, NARROW = 1500, 760                         # page widths with three columns, and with one


def muted(text: str, size: str = "9pt") -> str:
    return f'<span style="color:{theme.MUTED}; font-size:{size}">{text}</span>'


def tint(level: str) -> str:
    """Background and text colour of a coloured block, as in the metadata page's Checks."""
    if level not in CHECK_COLORS:
        return f"background: {theme.RAISED};"
    c = QColor(CHECK_COLORS[level])
    return f"background: rgba({c.red()}, {c.green()}, {c.blue()}, 34); color: {c.name()};"


def block(text: str, level: str) -> QLabel:
    w = label(text)
    w.setStyleSheet(f"{tint(level)} border-radius: 6px; padding: 7px 10px;")
    return w


class Dot(QWidget):
    """The line beside the steps, with a dot at each one."""

    def __init__(self, level: str):
        super().__init__()
        self.color = CHECK_COLORS.get(level, "#5a5d66")
        self.setFixedWidth(16)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(QRect(6, 0, 2, self.height()), QColor(theme.BORDER))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color))
        p.drawEllipse(QPointF(7, 12), 5, 5)


class AiLabelPage(QScrollArea):
    online_requested = Signal()                  # the user wants the record that Adobe keeps online

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(STYLE)
        host = QWidget()
        self.page = QVBoxLayout(host)
        self.page.setContentsMargins(18, 16, 18, 24)
        self.page.setSpacing(12)
        self.top = QVBoxLayout()
        self.top.setSpacing(12)
        self.page.addLayout(self.top)
        # left: where it shows and the tags; right: what the file carries and the steps
        self.columns, right = [QWidget() for _ in range(3)], QWidget()
        for column in self.columns:
            lay = QVBoxLayout(column)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(12)
        self.outer, self.inner = QBoxLayout(QBoxLayout.LeftToRight), QBoxLayout(QBoxLayout.TopToBottom, right)
        self.inner.setContentsMargins(0, 0, 0, 0)
        for lay, first, second in ((self.outer, self.columns[0], right), (self.inner, self.columns[1], self.columns[2])):
            lay.setSpacing(12)
            lay.addWidget(first)
            lay.addWidget(second)
        self.page.addLayout(self.outer)
        self.page.addStretch(1)
        self.setWidget(host)
        self._arrange()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        width = self.viewport().width()
        one, three = width <= NARROW, width >= WIDE
        self.outer.setDirection(QBoxLayout.TopToBottom if one else QBoxLayout.LeftToRight)
        self.inner.setDirection(QBoxLayout.LeftToRight if three else QBoxLayout.TopToBottom)
        for lay, stretches in ((self.outer, (0, 0) if one else (4, 9) if three else (4, 5)), (self.inner, (5, 4) if three else (0, 1))):
            for i, stretch in enumerate(stretches):
                lay.setStretch(i, stretch)

    # ------------------------------------------------------------------ content
    def show_result(self, report: dict, address: str | None, online: dict | None):
        """report = what ailabel.assess made of the file; address = Adobe's address of a record kept online, and online what
        was read there."""
        clear(self.top)
        for column in self.columns:
            clear(column.layout())
        self.top.addWidget(self._verdict(report))
        if address and not (online and online["records"]):
            self.top.addLayout(self._online(address, failed=bool(online)))
        self.top.addLayout(self._detectors())
        left, middle, right = (column.layout() for column in self.columns)
        left.addWidget(self._platforms(report))
        left.addWidget(self._tags(report["tags"]))
        middle.addWidget(self._signals(report["signals"]))
        if report["steps"]:
            right.addWidget(self._steps(report["steps"]))
        for lay in (left, middle, right):
            lay.addStretch(1)

    @staticmethod
    def _verdict(report: dict) -> QLabel:
        said = report["evidence"]
        return block(f'<p style="font-size:13pt; font-weight:600; margin:0 0 4px 0">{html.escape(said["title"])}</p>'
                     f'<p style="margin:0">{rich(said["text"])}</p>'
                     f'<p style="margin:8px 0 0 0; color:{theme.TEXT}"><b>Platforms: {html.escape(report["title"])}.</b> '
                     f'{rich(report["text"])}</p>', said["level"])

    def _online(self, address: str, failed: bool) -> QHBoxLayout:
        row = QHBoxLayout()
        button = QPushButton("Try again" if failed else "Read the record from Adobe")
        button.setToolTip(f"Asks {address}\nOnly this address goes to Adobe, not the image.")

        def ask():
            button.setEnabled(False)
            button.setText("Reading ...")
            self.online_requested.emit()
        button.clicked.connect(ask)
        row.addWidget(button)
        row.addWidget(label(muted("The record could not be read." if failed else
                                  "This file names a record of its edits that Adobe keeps online.")), 1)
        return row

    @staticmethod
    def _detectors() -> FlowLayout:
        flow = FlowLayout(gap=8)
        text = label(muted("Check the pixels, which the metadata cannot show:"), wrap=False)
        text.setContentsMargins(0, 7, 0, 7)
        flow.addWidget(text)
        for name, url, about in DETECTORS:
            button = QPushButton(f"{name} ↗")
            button.setToolTip(f"{about}. Opens in your browser; nothing is sent until you upload the image there.")
            button.clicked.connect(lambda _=False, url=url: webbrowser.open(url))
            flow.addWidget(button)
        return flow

    @staticmethod
    def _line() -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.BORDER};")
        return line

    def _platforms(self, report: dict) -> Card:
        card = Card("Where it will show")
        for i, p in enumerate(p for p in report["platforms"] if p["shown"]):
            if i:
                card.body.addWidget(self._line())
            text, level = PLATFORM_VERDICT[p["verdict"]]
            about = label(f'<b>{html.escape(p["name"])}</b> &nbsp;{muted(html.escape(p["label"]), "10pt")}<br>'
                          + muted(f'{html.escape(p["why"])} <a style="color:#8da4ef" href="{p["source"]}">source</a>'))
            about.setTextInteractionFlags(Qt.TextBrowserInteraction)
            about.setOpenExternalLinks(True)
            chip = label(text, wrap=False)
            chip.setStyleSheet(f"{tint(level)} border-radius: 4px; padding: 2px 8px;")
            row = QHBoxLayout()
            row.addWidget(about, 1)
            row.addWidget(chip, 0, Qt.AlignTop)
            card.body.addLayout(row)
        card.body.addWidget(self._line())
        card.body.addWidget(label(muted(f'{html.escape(report["blind"])} Rules checked {report["rules_checked"]}.')))
        return card

    def _tags(self, tags: dict) -> Card:
        card = Card("AI metadata in the file")
        for group in tags["groups"]:
            card.body.addWidget(label(f'<b>{html.escape(group["title"])}</b> &nbsp;{muted(html.escape(group["note"]))}'))
            for row in group["rows"]:
                mono = "font-family:Consolas,monospace"
                dim = "" if row["level"] else f"color:{theme.MUTED};"
                text = (f'<span style="{dim}{mono}; font-size:8.5pt">{html.escape(row["tag"])}</span><br>'
                        f'<span style="{mono}">{rich(row["value"]).replace(",", ",&#8203;").replace("/", "/&#8203;")}</span><br>'
                        f'<span style="{dim}font-size:9pt">{html.escape(row["means"])}</span>')
                if row["read_by"]:
                    names = [f'<b style="color:{theme.SEVERITY_COLORS[READ_BY[p["verdict"]]] if p["verdict"] in READ_BY else theme.TEXT}">'
                             f'{html.escape(p["name"]).replace(" ", "&nbsp;")}</b>' for p in row["read_by"]]
                    text += f'<br><span style="font-size:9pt">Read by {" · ".join(names)}</span>'
                elif row["read_by"] is not None:
                    text += '<br><span style="font-size:9pt">Read by no platform: only by people looking at the metadata</span>'
                card.body.addWidget(block(text, row["level"]))
        if tags["absent"]:
            card.body.addWidget(label(muted("Not in this file: " + ", ".join(html.escape(a) for a in tags["absent"]))))
        return card

    @staticmethod
    def _signals(signals: list[dict]) -> Card:
        card = Card("Why: what the file carries")
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        for i, s in enumerate(signals):
            name, value = html.escape(s["label"]), rich(s["value"])
            if s["level"] == "none":
                value = muted(value, "10pt")
            cell = block(f'{f"<span style=font-size:9pt>{name}</span>" if s["level"] in (ALERT, WARN) else muted(name)}<br>'
                         f'<b>{value}</b>', s["level"])
            cell.setAlignment(Qt.AlignTop)
            cell.setToolTip(html.escape(s["tags"]))
            grid.addWidget(cell, i // 2, i % 2)
        card.body.addLayout(grid)
        return card

    @staticmethod
    def _steps(steps: list[dict]) -> Card:
        card = Card("Steps in the file")
        rows = QVBoxLayout()
        rows.setSpacing(0)
        for s in steps:
            text = html.escape(s["text"])
            if s["level"] in (ALERT, WARN):
                text = f'<span style="color:{CHECK_COLORS[s["level"]]}">{f"<b>{text}</b>" if s["level"] == ALERT else text}</span>'
            line = label((muted(html.escape(s["time"])) + "&nbsp; " if s["time"] else "") + text)
            line.setContentsMargins(0, 3, 0, 7)
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(Dot(s["level"]))
            row.addWidget(line, 1)
            rows.addLayout(row)
        card.body.addLayout(rows)
        return card
