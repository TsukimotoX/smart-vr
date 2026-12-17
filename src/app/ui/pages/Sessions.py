import sqlite3
from datetime import datetime
from contextlib import closing

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
from data.database import Database

class Sessions(QWidget):
    def __init__(self, sessionService):
        super().__init__()
        self.sessionService = sessionService
        self.sessions = []

        self.setObjectName("Sessions")
        layout = QVBoxLayout(self)

        title = QLabel("Сессии")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        stats = QHBoxLayout()
        layout.addLayout(stats)

        self.duration = QLabel("Время: 0 сек.")
        self.packets = QLabel("Пакеты: 0")
        self.events = QLabel("События: 0")
        self.lost = QLabel("Потеряно: 0")

        for label in [self.duration, self.packets, self.events, self.lost]:
            label.setObjectName("Stat")
            stats.addWidget(label)

        self.status = QLabel("Нет активной сессии")
        layout.addWidget(self.status)

        layout.addWidget(QLabel("История сессий"))

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["ID", "Конфигурация", "Начало", "Конец","Статус", "Измерения", "События"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)

        layout.addWidget(QLabel("Последние события выбранной сессии"))

        self.eventTable = QTableWidget(0, 5)
        self.eventTable.setHorizontalHeaderLabels(["Устройство", "Время (мкс)", "Кнопка", "Событие", "Значение"])
        self.eventTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.eventTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.eventTable)

        refreshButton = QPushButton("Обновить историю")
        refreshButton.clicked.connect(self.refresh)
        layout.addWidget(refreshButton)

        self.table.itemSelectionChanged.connect(self.loadEvents)

        self.sessionService.statsChanged.connect(self.updateStats)
        self.sessionService.sessionStarted.connect(self.sessionChanged)
        self.sessionService.sessionFinished.connect(self.sessionChanged)

        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def formatTime(self, timestamp):
        if timestamp is None: return "—"
        return datetime.fromtimestamp(timestamp).strftime("%d.%m.%Y %H:%M:%S")

    def sessionChanged(self, sessionId):
        self.refresh()

    def updateStats(self, stats):
        self.duration.setText(f'Время: {int(stats["seconds"])} сек.')
        self.packets.setText(f'Пакеты: {stats["packets"]}')
        self.events.setText(f'События: {stats["events"]}')
        self.lost.setText(f'Потеряно: {stats["lost"]}')

        sessionId = stats["session_id"]

        if sessionId is None: self.status.setText("Нет активной сессии")
        elif stats["failed"]: self.status.setText("Ошибка записи сессии")
        else: self.status.setText(f"Активная сессия: #{sessionId}")

    def refresh(self):
        self.updateStats(self.sessionService.getStats())

        try:
            self.sessions = self.sessionService.getHistory()
            self.table.clearSelection()
            self.eventTable.setRowCount(0)
            self.table.setRowCount(len(self.sessions))
            statuses = { "ACTIVE": "Активна", "FINISHED": "Завершена", "ABORTED": "Прервана" }

            for row, session in enumerate(self.sessions):
                values = [session["id"], session["setup_name"], self.formatTime(session["started_at"]),self.formatTime(session["ended_at"]),
                          statuses.get(session["status"], session["status"]), session["samples"], session["events"]]

                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))

        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка", str(error))

    def loadEvents(self):
        row = self.table.currentRow()

        if not self.table.selectedItems() or not 0 <= row < len(self.sessions):
            self.eventTable.setRowCount(0)
            return

        sessionId = self.sessions[row]["id"]

        try:
            with closing(Database.connect()) as connection:
                events = connection.execute("""SELECT d.name, e.timestamp_us, e.control_code, e.event_type, e.value
                    FROM InputEvent e JOIN Device d ON d.id = e.device_id WHERE e.session_id = ? ORDER BY e.id DESC LIMIT 100""", 
                    (sessionId,)).fetchall()

            self.eventTable.setRowCount(len(events))

            for row, event in enumerate(events):
                for column, value in enumerate(event):
                    self.eventTable.setItem(row, column, QTableWidgetItem(str(value)))

        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка", str(error))