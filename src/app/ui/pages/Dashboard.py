from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox


class Dashboard(QWidget):
    def __init__(self, deviceService, trackingService, sessionService):
        super().__init__()
        self.deviceService = deviceService
        self.trackingService = trackingService
        self.sessionService = sessionService
        self.packetCount = 0

        self.setObjectName("Dashboard")
        layout = QVBoxLayout(self)

        title = QLabel("Главная")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        stats = QHBoxLayout()
        layout.addLayout(stats)

        self.deviceStat = QLabel("Устройства: 0 / 0")
        self.calibrationStat = QLabel("Калибровка: 0 / 0")
        self.packetStat = QLabel("Пакеты/с: 0")

        for label in [self.deviceStat, self.calibrationStat, self.packetStat]:
            label.setObjectName("Stat")
            stats.addWidget(label)

        self.setupLabel = QLabel("Конфигурация не выбрана")
        layout.addWidget(self.setupLabel)

        layout.addWidget(QLabel("Устройства"))

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Название", "Состояние", "IMU"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.sessionButton = QPushButton("Начать сессию")
        self.sessionButton.setObjectName("Primary")
        self.sessionButton.setFixedHeight(60)
        self.sessionButton.clicked.connect(self.toggleSession)
        layout.addWidget(self.sessionButton)

        self.deviceService.telemetryReceived.connect(self.countPacket)
        self.sessionService.errorOccurred.connect(self.showError)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

        self.refresh()

    def countPacket(self, packet):
        self.packetCount += 1

    def refresh(self):
        devices = self.deviceService.getDevices()
        online = 0
        self.table.setRowCount(len(devices))

        for row, device in enumerate(devices):
            if device["online"]: online += 1
            status = "Онлайн" if device["online"] else "Офлайн"
            imu = "—"
            if device["type"] == "CONTROLLER": imu = "Готов" if device["online"] and device["imu_ready"] else "Недоступен"

            self.table.setItem(row, 0, QTableWidgetItem(device["name"]))
            self.table.setItem(row, 1, QTableWidgetItem(status))
            self.table.setItem(row, 2, QTableWidgetItem(imu))

        self.deviceStat.setText(f"Устройства: {online} / {len(devices)}")
        
        calibrated = len(self.trackingService.referenceReady)
        total = len(self.trackingService.members)
        self.calibrationStat.setText(f"Калибровка: {calibrated} / {total}")

        self.packetStat.setText(f"Пакеты/с: {self.packetCount}")
        self.packetCount = 0

        setupId = self.trackingService.setupId
        if setupId is not None: self.setupLabel.setText(f"Активная конфигурация: #{setupId}")
        else: self.setupLabel.setText("Конфигурация не выбрана")

        recording = self.sessionService.sessionId is not None
        self.sessionButton.setEnabled(recording or total > 0)
        self.sessionButton.setText("Завершить сессию" if recording else "Начать сессию")

    def toggleSession(self):
        if self.sessionService.sessionId is None:
            self.sessionService.start(self.trackingService.setupId)
        else:
            self.sessionService.stop()

    def showError(self, message):
        QMessageBox.warning(self, "Ошибка сессии", message)