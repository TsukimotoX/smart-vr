import sqlite3
from datetime import datetime
from contextlib import closing
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QFrame, QMessageBox
from data.database import Database

class Sessions(QWidget):
    def __init__(self,sessionService):
        super().__init__()
        self.sessionService = sessionService
        self.sessions = []
        self.setObjectName('Sessions')

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel('Сессии')
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel('История движения и действий пользователя')
        subtitle.setObjectName('Muted')
        layout.addWidget(subtitle)

        stats = QHBoxLayout()
        layout.addLayout(stats)

        self.duration = QLabel('0 с')

        self.packets = QLabel('0')

        self.events = QLabel('0')

        self.lost = QLabel('0')

        for name,value in [('Время записи',self.duration),('Пакеты',self.packets),('События',self.events),('Потери',self.lost)]:
            panel = QFrame()
            panel.setObjectName('Panel')

            col = QVBoxLayout(panel)

            caption = QLabel(name)
            caption.setObjectName('Muted')
            value.setObjectName('Metric')
            col.addWidget(caption)
            col.addWidget(value)
            stats.addWidget(panel)

        self.status = QLabel('Нет активной сессии')
        self.status.setObjectName('Status')
        layout.addWidget(self.status)

        middle = QHBoxLayout()
        layout.addLayout(middle,1)

        historyPanel = QFrame()
        historyPanel.setObjectName('Panel')

        historyLayout = QVBoxLayout(historyPanel)

        heading = QLabel('История сессий')
        heading.setObjectName('Heading')
        historyLayout.addWidget(heading)

        self.history = QListWidget()
        historyLayout.addWidget(self.history,1)

        refresh = QPushButton('Обновить историю')

        refresh.clicked.connect(self.refresh)
        historyLayout.addWidget(refresh)
        middle.addWidget(historyPanel,2)

        detailPanel = QFrame()
        detailPanel.setObjectName('Panel')

        detailLayout = QVBoxLayout(detailPanel)

        self.detail = QLabel('Выберите сессию')
        self.detail.setObjectName('Heading')
        self.detail.setWordWrap(True)
        detailLayout.addWidget(self.detail)

        self.summary = QLabel('Здесь появятся сведения о записи')
        self.summary.setWordWrap(True)
        self.summary.setObjectName('Muted')
        detailLayout.addWidget(self.summary)
        detailLayout.addWidget(QLabel('События кнопок'))

        self.eventList = QListWidget()
        detailLayout.addWidget(self.eventList,1)
        middle.addWidget(detailPanel,3)

        self.history.currentRowChanged.connect(self.loadEvents)
        sessionService.statsChanged.connect(self.updateStats)
        sessionService.sessionStarted.connect(self.sessionChanged)
        sessionService.sessionFinished.connect(self.sessionChanged)
        self.refresh()

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh()

    def sessionChanged(self,sessionId):
        self.refresh()

    def formatTime(self,timestamp):
        return datetime.fromtimestamp(timestamp).strftime('%d.%m.%Y %H:%M:%S') if timestamp is not None else '—'

    def updateStats(self,stats):
        self.duration.setText(f"{int(stats['seconds'])} с")
        self.packets.setText(str(stats['packets']))
        self.events.setText(str(stats['events']))
        self.lost.setText(str(stats['lost']))
        self.status.setText('Ошибка записи' if stats['failed'] else 'Идёт запись' if stats['session_id'] is not None else 'Нет активной сессии')

    def refresh(self):
        self.updateStats(self.sessionService.getStats())

        try:
            self.sessions = self.sessionService.getHistory()
            self.history.clear()
            statuses = {'ACTIVE':'Активна','FINISHED':'Завершена','ABORTED':'Прервана'}

            for s in self.sessions:
                self.history.addItem(f"#{s['id']}  {s['setup_name']}\n{self.formatTime(s['started_at'])}\n{statuses.get(s['status'],s['status'])}  ·  {s['samples']} измерений")

            if self.sessions:
                self.history.setCurrentRow(0)
            else:
                self.loadEvents(-1)
        except (sqlite3.Error,OSError) as error:
            QMessageBox.warning(self,'Ошибка',str(error))

    def loadEvents(self,row):
        self.eventList.clear()

        if not 0<=row<len(self.sessions):
            self.detail.setText('Выберите сессию')
            self.summary.setText('Здесь появятся сведения о записи')

            return

        s = self.sessions[row]
        self.detail.setText(f"Сессия #{s['id']} · {s['setup_name']}")
        self.summary.setText(f"Начало: {self.formatTime(s['started_at'])}\nКонец: {self.formatTime(s['ended_at'])}\nИзмерения: {s['samples']}   ·   События: {s['events']}")

        try:
            with closing(Database.connect()) as connection:
                rows = connection.execute('SELECT d.name,e.timestamp_us,e.control_code,e.event_type,e.value FROM InputEvent e JOIN Device d ON d.id=e.device_id WHERE e.session_id=? ORDER BY e.id DESC LIMIT 100',(s['id'],)).fetchall()

            for name,stamp,code,event,value in rows:
                action = {'PRESS':'Нажатие','RELEASE':'Отпускание'}.get(event,event)
                self.eventList.addItem(f'{action} · {code}\n{name}  ·  {stamp} мкс')
        except (sqlite3.Error,OSError) as error:
            QMessageBox.warning(self,'Ошибка',str(error))
