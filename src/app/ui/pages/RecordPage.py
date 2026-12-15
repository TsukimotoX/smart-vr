import math
import sqlite3
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QPushButton, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QComboBox,
    QMessageBox, QAbstractItemView, QHeaderView, QTabWidget
)
from data.repos.TableRepo import TableRepository

class RecordDialog(QDialog):
    def __init__(self, fields, record=None, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Изменить запись" if record is not None else "Добавить запись")
        self.fields = fields
        self.inputs = {}
        self.values = {}

        layout = QFormLayout(self)

        # Поле: имя, подпись, тип или список значений, начальное значение.
        for name, label, kind, default in fields:
            value = record[name] if record is not None else default

            if isinstance(kind, tuple):
                widget = QComboBox()
                widget.addItems(kind)
                widget.setCurrentText(str(value))
            else:
                widget = QLineEdit("" if value is None else str(value))

            self.inputs[name] = widget
            layout.addRow(label, widget)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def save(self):
        try:
            for name, label, kind, default in self.fields:
                widget = self.inputs[name]
                value = widget.currentText() if isinstance(widget, QComboBox) else widget.text().strip()

                if value == "":
                    if isinstance(kind, str) and kind.endswith("?"):
                        value = None
                    else:
                        raise ValueError(f"Заполните поле: {label}")
                elif kind in ("int", "int?"):
                    value = int(value)
                elif kind in ("float", "float?"):
                    value = float(value.replace(",", "."))
                    if not math.isfinite(value):
                        raise ValueError(f"Некорректное число: {label}")

                self.values[name] = value

        except ValueError as error:
            QMessageBox.warning(self, "Некорректные данные", str(error))
            return

        self.accept()


class RecordPage(QWidget):
    def __init__(self, title, repository, columns, fields=None):
        super().__init__()

        self.setObjectName(title)
        self.repository = repository
        self.columns = columns
        self.fields = fields
        self.records = []

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(title))

        self.table = QTableWidget(0, len(columns))
        self.table.setHorizontalHeaderLabels([label for name, label in columns])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        layout.addLayout(buttons)

        if fields is not None:
            actions = [
                ("Добавить", self.createRecord),
                ("Изменить", self.updateRecord),
                ("Удалить", self.deleteRecord)
            ]
        else:
            actions = []

        for text, action in actions + [("Обновить", self.loadRecords)]:
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)

        self.loadRecords()

    def showEvent(self, event):
        super().showEvent(event)
        self.loadRecords()

    def loadRecords(self):
        try:
            self.records = self.repository.getAll()
            self.table.setRowCount(len(self.records))

            for row, record in enumerate(self.records):
                for column, (field, label) in enumerate(self.columns):
                    value = record[field]
                    self.table.setItem(row, column, QTableWidgetItem(str(value) if value is not None else "—"))
        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка базы данных", str(error))

    def getSelectedRecord(self):
        row = self.table.currentRow()

        if row < 0 or row >= len(self.records):
            QMessageBox.information(self, "SmartVR", "Выберите запись в таблице.")
            return None

        return self.records[row]

    def createRecord(self):
        self.editRecord()

    def updateRecord(self):
        record = self.getSelectedRecord()
        if record is not None:
            self.editRecord(record)

    def editRecord(self, record=None):
        dialog = RecordDialog(self.fields, record, self)

        while dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                if record is None:
                    self.repository.create(dialog.values)
                else:
                    self.repository.update(record, dialog.values)
                self.loadRecords()
                return
            except (sqlite3.Error, ValueError, OSError) as error:
                QMessageBox.warning(self, "Не удалось сохранить", str(error))

    def deleteRecord(self):
        record = self.getSelectedRecord()
        if record is None:
            return

        answer = QMessageBox.question(
            self, "Удаление записи",
            "Удалить выбранную запись? Связанные записи могут быть удалены каскадно."
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.repository.delete(record)
            self.loadRecords()
        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Не удалось удалить", str(error))


class RecordTabs(QWidget):
    def __init__(self, title, pages):
        super().__init__()
        self.setObjectName(title)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        for label, page in pages:
            tabs.addTab(page, label)
