import sqlite3
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QInputDialog, QMessageBox, QListWidget
from data.repos.TableRepo import TableRepository
from ui.dialogs.Calibration import Calibration

class Setups(QWidget):
    def __init__(self, deviceService, trackingService, sessionService):
        super().__init__()
        self.deviceService = deviceService
        self.trackingService = trackingService
        self.sessionService = sessionService

        self.setupRepo = TableRepository("VRSetup", createTime=("created_at", "updated_at"), updateTime=("updated_at",))
        self.memberRepo = TableRepository("SetupDevice", keys=("setup_id", "device_id"))

        self.setObjectName("Setups")
        layout = QVBoxLayout(self)

        title = QLabel("Конфигурации")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        controls = QHBoxLayout()
        layout.addLayout(controls)

        self.setupBox = QComboBox()
        controls.addWidget(self.setupBox, 1)

        createButton = QPushButton("Создать")
        createButton.clicked.connect(self.createSetup)
        controls.addWidget(createButton)

        self.activeLabel = QLabel("Нет активной конфигурации")
        layout.addWidget(self.activeLabel)

        layout.addWidget(QLabel("Состав конфигурации"))

        self.members = QListWidget()
        layout.addWidget(self.members)

        assignment = QHBoxLayout()
        layout.addLayout(assignment)

        self.deviceBox = QComboBox()
        assignment.addWidget(self.deviceBox, 1)

        self.roleBox = QComboBox()
        self.roleBox.addItem("Левый контроллер", "LEFT_CONTROLLER")
        self.roleBox.addItem("Правый контроллер", "RIGHT_CONTROLLER")
        self.roleBox.addItem("Трекер", "TRACKER")
        assignment.addWidget(self.roleBox)

        addButton = QPushButton("Назначить")
        addButton.clicked.connect(self.assignDevice)
        assignment.addWidget(addButton)

        activateButton = QPushButton("Активировать")
        activateButton.setObjectName("Primary")
        activateButton.clicked.connect(self.activateSetup)
        layout.addWidget(activateButton)

        calibrationButton = QPushButton("Калибровка")
        calibrationButton.clicked.connect(self.openCalibration)
        layout.addWidget(calibrationButton)
        self.trackingService.errorOccurred.connect(self.showError)

        self.setupBox.currentIndexChanged.connect(self.loadMembers)

        self.loadSetups()

    def showEvent(self, event):
        super().showEvent(event)

        self.deviceBox.clear()

        for device in self.deviceService.getDevices():
            if device["type"] == "CONTROLLER":
                self.deviceBox.addItem(device["name"], device["id"])

        self.loadMembers()

    def loadSetups(self):
        self.setupBox.clear()

        for setup in self.setupRepo.getAll():
            self.setupBox.addItem(setup["name"], setup["id"])

    def loadMembers(self):
        self.members.clear()

        setupId = self.setupBox.currentData()
        devices = self.deviceService.getDevices()

        for member in self.memberRepo.getAll():
            if member["setup_id"] != setupId:
                continue

            for device in devices:
                if device["id"] == member["device_id"]:
                    self.members.addItem(f'{device["name"]} — {member["role"]}')

    def createSetup(self):
        name, accepted = QInputDialog.getText(self, "Конфигурация", "Название:")
        if not accepted or not name.strip(): return

        try:
            setupId = self.setupRepo.create({"name": name.strip()})
            self.loadSetups()
            self.setupBox.setCurrentIndex(self.setupBox.findData(setupId))
        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка", str(error))

    def assignDevice(self):
        if self.sessionService.sessionId is not None: return

        setupId = self.setupBox.currentData()
        deviceId = self.deviceBox.currentData()
        role = self.roleBox.currentData()
        if setupId is None or deviceId is None: return
        
        try:
            existing = None

            for member in self.memberRepo.getAll():
                if member["setup_id"] != setupId: continue
                if member["device_id"] == deviceId: existing = member
                elif member["role"] == role and role != "TRACKER" and member["enabled"]:
                    QMessageBox.warning(self, "Ошибка", "Роль уже занята")
                    return

            if existing is None: self.memberRepo.create({ "setup_id": setupId, "device_id": deviceId, "role": role, "enabled": 1})
            else: self.memberRepo.update(existing, { "role": role, "enabled": 1 })

            self.loadMembers()
            if self.trackingService.setupId == setupId:
                self.trackingService.setSetup(setupId)
        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка", str(error))

    def activateSetup(self):
        if self.sessionService.sessionId is not None: return
        setupId = self.setupBox.currentData()
        if setupId is None: return

        try:
            if self.trackingService.setupId != setupId: self.trackingService.setSetup(setupId)
            self.activeLabel.setText(f"Активная конфигурация: {self.setupBox.currentText()}")
        except (sqlite3.Error, OSError) as error:
            QMessageBox.warning(self, "Ошибка", str(error))

    def openCalibration(self):
        if self.sessionService.sessionId is not None: return
        dialog = Calibration(self.trackingService)
        dialog.exec()

    def showError(self, message):
        QMessageBox.warning(self, "Ошибка", message)