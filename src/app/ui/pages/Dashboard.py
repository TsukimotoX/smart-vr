import json
import math
import time
import sqlite3
from contextlib import closing
from PySide6.QtCore import QTimer, QSettings
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QCheckBox, QTableWidget, QTableWidgetItem, QMessageBox
)
from data.database import Database

class Dashboard(QWidget):
    def __init__(self):
        super().__init__()

        self.setObjectName("Dashboard")
        self.connection = None
        self.mqtt = None
        self.buffer = b""
        self.devices = {}
        self.demoSequence = 0
        self.demoStart = 0
        self.settings = QSettings("SmartVR", "SmartVR")

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.objectName()))

        self.summary = QLabel()
        layout.addWidget(self.summary)

        controls = QHBoxLayout()
        layout.addLayout(controls)

        self.port = QComboBox()
        self.port.setEditable(True)
        controls.addWidget(self.port, 1)

        refresh = QPushButton("Найти COM-порты")
        refresh.clicked.connect(self.loadPorts)
        controls.addWidget(refresh)

        self.connectButton = QPushButton("Подключить USB")
        self.connectButton.clicked.connect(self.toggleConnection)
        controls.addWidget(self.connectButton)

        self.mqttEnabled = QCheckBox("Публиковать через MQTT")
        self.mqttEnabled.toggled.connect(self.toggleMqtt)
        layout.addWidget(self.mqttEnabled)

        self.mqttStatus = QLabel("MQTT выключен")
        layout.addWidget(self.mqttStatus)

        self.demoEnabled = QCheckBox("Демонстрационные данные (симуляция, без устройства)")
        self.demoEnabled.toggled.connect(self.toggleDemo)
        layout.addWidget(self.demoEnabled)

        self.status = QLabel("USB не подключён")
        layout.addWidget(self.status)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "UID", "Sequence", "Время (мкс)", "Ax", "Ay", "Az", "Gx", "Gy", "Gz"
        ])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)
        layout.addWidget(QLabel("Ускорение: м/с²; угловая скорость: рад/с. Данные IMU без вычисления позиции."))

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.readPackets)
        self.timer.start(30)

        QApplication.instance().aboutToQuit.connect(self.closeConnections)

        self.loadPorts()
        self.loadSummary()

    def showEvent(self, event):
        super().showEvent(event)
        self.loadSummary()

    def loadSummary(self):
        try:
            with closing(Database.connect()) as connection:
                devices = connection.execute("SELECT COUNT(*) FROM Device").fetchone()[0]
                setups = connection.execute("SELECT COUNT(*) FROM VRSetup").fetchone()[0]
                sessions = connection.execute("SELECT COUNT(*) FROM Session").fetchone()[0]
            self.summary.setText(f"Устройства: {devices} | Конфигурации: {setups} | Сессии: {sessions}")
        except (sqlite3.Error, OSError) as error:
            self.summary.setText(str(error))

    def loadPorts(self):
        current = self.port.currentText() or self.settings.value("serial/port", "", type=str)

        try:
            from serial.tools import list_ports
            self.port.clear()
            self.port.addItems([port.device for port in list_ports.comports()])
            if current:
                self.port.setCurrentText(current)
        except ImportError:
            self.status.setText("Установите pyserial для USB-подключения.")

    def toggleConnection(self):
        if self.connection is not None:
            self.disconnectDevice()
            return

        try:
            import serial
            port = self.port.currentText().strip()

            if not port:
                raise ValueError("Выберите COM-порт приёмника.")

            self.connection = serial.Serial(port, 115200, timeout=0)
            self.demoEnabled.setChecked(False)
            self.settings.setValue("serial/port", port)
            self.buffer = b""
            self.devices.clear()
            self.table.setRowCount(0)
            self.status.setText(f"USB подключён: {port}")
            self.connectButton.setText("Отключить USB")
        except Exception as error:
            QMessageBox.warning(self, "USB", str(error))

    def disconnectDevice(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

        self.buffer = b""
        self.connectButton.setText("Подключить USB")
        self.status.setText("USB не подключён")

    def toggleDemo(self, enabled):
        if enabled:
            self.disconnectDevice()
            self.devices.clear()
            self.table.setRowCount(0)
            self.demoSequence = 0
            self.demoStart = time.monotonic_ns()
            self.status.setText("ДЕМО: искусственные данные, не показания BMI160")
        elif self.connection is None:
            self.status.setText("USB не подключён")

    def readPackets(self):
        if self.mqtt is not None:
            self.mqttStatus.setText("MQTT подключён" if self.mqtt.is_connected() else "MQTT: ожидание брокера")
        else:
            self.mqttStatus.setText("MQTT выключен")

        if self.demoEnabled.isChecked():
            elapsed = (time.monotonic_ns() - self.demoStart) // 1000
            phase = elapsed / 1000000
            self.showPacket({
                "uid": "DEMO-IMU",
                "sequence": self.demoSequence,
                "timestamp_us": elapsed,
                "accel": [math.sin(phase), 0.0, 9.80665],
                "gyro": [0.0, math.cos(phase) * 0.2, 0.0],
                "simulated": True
            })
            self.demoSequence += 1
            return

        if self.connection is None:
            return

        try:
            self.buffer += self.connection.read(min(self.connection.in_waiting, 8192))
        except (OSError, ValueError) as error:
            self.disconnectDevice()
            self.status.setText(f"Ошибка USB: {error}")
            return

        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)

            if not line.startswith(b"SMARTVR "):
                continue

            try:
                packet = json.loads(line[len(b"SMARTVR "):])
                self.showPacket(packet)

            except (ValueError, KeyError, TypeError):
                continue

        if len(self.buffer) > 16384:
            self.buffer = b""

    def showPacket(self, packet):
        uid = packet["uid"]
        accel = packet["accel"]
        gyro = packet["gyro"]

        if not isinstance(uid, str) or len(accel) != 3 or len(gyro) != 3:
            return

        values = [uid, packet["sequence"], packet["timestamp_us"], *accel, *gyro]

        if uid not in self.devices:
            self.devices[uid] = self.table.rowCount()
            self.table.insertRow(self.devices[uid])

        for column, value in enumerate(values):
            item = QTableWidgetItem(f"{value:.3f}" if isinstance(value, float) else str(value))
            self.table.setItem(self.devices[uid], column, item)

        if self.mqtt is not None and self.mqtt.is_connected():
            self.mqtt.publish(f"smartvr/telemetry/{uid}", json.dumps(packet), qos=0)

    def toggleMqtt(self, enabled):
        if not enabled:
            self.stopMqtt()
            return

        try:
            import paho.mqtt.client as mqtt

            self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            host = self.settings.value("mqtt/host", "localhost", type=str)
            port = self.settings.value("mqtt/port", 1883, type=int)
            self.mqtt.connect_async(host, port, 30)
            self.mqtt.loop_start()
        except Exception as error:
            self.stopMqtt()
            self.mqttEnabled.setChecked(False)
            QMessageBox.warning(self, "MQTT", str(error))

    def stopMqtt(self):
        if self.mqtt is not None:
            self.mqtt.disconnect()
            self.mqtt.loop_stop()
            self.mqtt = None

    def closeConnections(self):
        self.disconnectDevice()
        self.stopMqtt()
