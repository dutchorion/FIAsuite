"""Table cells that wrap instead of being cut off."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPalette, QTextLayout, QTextOption
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem


class WrapDelegate(QStyledItemDelegate):
    """Table cells that wrap at word boundaries, and inside long words (tag names, hashes) only where they must,
    so no text is cut off. Row heights follow from sizeHint; the table recomputes them when a column changes width."""
    PAD = 4

    @staticmethod
    def _option() -> QTextOption:
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        return option

    def _height(self, text: str, font, width: float) -> float:
        layout = QTextLayout(text, font)
        layout.setTextOption(self._option())
        layout.beginLayout()
        height = 0.0
        while (line := layout.createLine()).isValid():
            line.setLineWidth(max(width, 1.0))
            height += line.height()
        layout.endLayout()
        return height

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text, opt.text = opt.text, ""
        style = opt.widget.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)    # background and selection
        if (brush := index.data(Qt.BackgroundRole)) and not opt.state & QStyle.State_Selected:     # a stylesheet drops it
            painter.fillRect(opt.rect, brush)
        rect = QRectF(style.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget)).adjusted(
            self.PAD, self.PAD / 2, -self.PAD, 0)
        painter.save()
        painter.setFont(opt.font)
        selected = opt.state & QStyle.State_Selected
        painter.setPen(opt.palette.color(QPalette.HighlightedText if selected else QPalette.Text))
        painter.drawText(rect, text, self._option())
        painter.restore()

    def sizeHint(self, option, index):
        hint = super().sizeHint(option, index)
        width = self.parent().columnWidth(index.column()) - 2 * self.PAD - 6
        text = str(index.data() or "")
        font = index.data(Qt.FontRole) or option.font
        hint.setHeight(max(hint.height(), int(self._height(text, font, width) + self.PAD + 4)))
        return hint
