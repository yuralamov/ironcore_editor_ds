"""Кастомные Qt-виджеты IronCore Editor.

SelectAllDoubleSpinBox / SelectAllSpinBox:
  клик в поле выделяет всё число → ввод заменяет значение.
  Работает и по фокусу (Tab), и по клику мыши.

QTimer.singleShot(0, ...) — чтобы selectAll выполнился ПОСЛЕ внутренней
обработки Qt (mousePressEvent сбрасывает курсор в позицию клика).
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDoubleSpinBox, QSpinBox


class SelectAllDoubleSpinBox(QDoubleSpinBox):
    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            QTimer.singleShot(0, self.selectAll)


class SelectAllSpinBox(QSpinBox):
    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            QTimer.singleShot(0, self.selectAll)
