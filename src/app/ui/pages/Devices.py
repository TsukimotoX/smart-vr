import sqlite3
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QInputDialog, QMessageBox

class Devices(QWidget):
    def __init__(self, deviceService):
        super().__init__()
        self.deviceService = deviceService
        self.devices = []

        self.setObjectName("Devices")
        layout = QVBoxLayout(self)

        title = QLabel("Устройства")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Название", "UID", "Состояние", "Прошивка", "RSSI"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)

        controls = QHBoxLayout()
        layout.addLayout(controls)

        registerButton = QPushButton("Зарегистрировать")
        registerButton.setObjectName("Primary")
        registerButton.clicked.connect(self.registerDevice)
        controls.addWidget(registerButton)

        renameButton = QPushButton("Переименовать")
        renameButton.clicked.connect(self.renameDevice)
        controls.addWidget(renameButton)

        self.deviceService.devicesChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.devices = self.deviceService.getDevices()

        for packet in self.deviceService.getPendingDevices():
            self.devices.append({
                "hardware_uid": packet["uid"],
                "name": "Новое устройство",
                "online": True,
                "firmware_version": packet.get("firmware_version"),
                "rssi": packet.get("rssi"),
                "pending": True
            })
        
        self.table.setRowCount(len(self.devices))

        for row, device in enumerate(self.devices):
            status = "Онлайн" if device["online"] else "Офлайн"
            if device.get("pending"): status = "Не зарегистрирован"

            values = [device["name"], device["hardware_uid"], status, device["firmware_version"] or "—",
                      device["rssi"] if device["online"] and device["rssi"] is not None else "—"]

            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))

    def registerDevice(self):
        row = self.table.currentRow()
        if row < 0: return

        device = self.devices[row]
        if not device.get("pending"): return

        name, accepted = QInputDialog.getText(self, "Регистрация", "Название устройства:")
        if accepted:
            try: self.deviceService.registerDevice(device["hardware_uid"], name)
            except (ValueError, sqlite3.Error, OSError) as error:
                QMessageBox.warning(self, "Ошибка", str(error))

    def renameDevice(self):
        row = self.table.currentRow()
        if row < 0: return

        device = self.devices[row]
        if device.get("pending"): return

        name, accepted = QInputDialog.getText(self, "Переименование", "Новое название:",text=device["name"])
        if accepted:
            try: self.deviceService.renameDevice(device["hardware_uid"], name)
            except (ValueError, sqlite3.Error, OSError) as error:
                QMessageBox.warning(self, "Ошибка", str(error))