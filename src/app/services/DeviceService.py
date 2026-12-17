import time
import math

from PySide6.QtCore import QObject, Signal, QTimer
from data.repos.DevicesRepo import DeviceRepository

class DeviceService(QObject):
    deviceDiscovered = Signal(str)
    devicesChanged = Signal()
    telemetryReceived = Signal(dict)

    def __init__(self, serialService):
        super().__init__()

        self.repository = DeviceRepository()

        self.registered = {}
        self.live = {}
        self.lastSaved = {}

        self.loadDevices()

        serialService.packetReceived.connect(self.handlePacket)
        serialService.receiverReceived.connect(self.handleReceiver)
        serialService.disconnected.connect(self.handleDisconnect)

        self.timer = QTimer(self)

        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

    def loadDevices(self):
        self.registered = { row["hardware_uid"]: dict(row) for row in self.repository.getAll() }

    def refresh(self):
        self.devicesChanged.emit()

    def handleReceiver(self, packet):
        uid = packet["uid"]

        self.updateLive(packet, "RECEIVER")

        if uid not in self.registered:
            self.registerDevice(uid, "USB-приёмник")

        self.updateLastSeen(uid)

    def handlePacket(self, packet):
        if not self.validatePacket(packet):
            return

        uid = packet["uid"]
        discovered = uid not in self.live

        self.updateLive(packet, "CONTROLLER")

        if uid in self.registered:
            self.updateLastSeen(uid)
            self.telemetryReceived.emit(packet)

        elif discovered:
            self.deviceDiscovered.emit(uid)

    def updateLive(self, packet, deviceType):
        uid = packet["uid"]

        self.live[uid] = {
            "type": deviceType,
            "packet": packet,
            "lastSeen": time.monotonic()
        }

    def handleDisconnect(self):
        for device in self.live.values():
            device["lastSeen"] = 0

        self.devicesChanged.emit()

    def validatePacket(self, packet):
        for key in ("accel", "gyro"):
            values = packet.get(key)

            if not isinstance(values, list) or len(values) != 3:
                return False

            for value in values:
                if type(value) not in (int, float):
                    return False

                if not math.isfinite(value):
                    return False

        buttons = packet.get("buttons")

        if not isinstance(buttons, list) or len(buttons) != 2:
            return False

        if not all(isinstance(value, bool) for value in buttons):
            return False

        for key in ("sequence", "timestamp_us"):
            value = packet.get(key)

            if type(value) is not int or value < 0:
                return False

        return isinstance(packet.get("imu_ready"), bool)

    def registerDevice(self, uid, name):
        if uid in self.registered:
            return self.registered[uid]["id"]

        name = name.strip()

        if not name:
            raise ValueError("Введите название устройства")

        device = self.live[uid]
        packet = device["packet"]

        model = ("ESP32-C3" if device["type"] == "RECEIVER" else "ESP32 + BMI160")

        deviceId = self.repository.create({
            "hardware_uid": uid,
            "name": name,
            "type": device["type"],
            "model": model,
            "firmware_version": packet.get("firmware_version"),
            "last_seen_at": int(time.time())
        })

        self.lastSaved[uid] = time.monotonic()

        self.loadDevices()
        self.devicesChanged.emit()

        return deviceId

    def updateLastSeen(self, uid):
        now = time.monotonic()

        if now - self.lastSaved.get(uid, -10) < 5:
            return

        device = self.registered[uid]
        packet = self.live[uid]["packet"]

        values = {
            "last_seen_at": int(time.time()),
            "firmware_version": packet.get("firmware_version")
        }

        self.repository.update(device, values)

        device.update(values)
        self.lastSaved[uid] = now

    def isOnline(self, uid):
        device = self.live.get(uid)

        if device is None or device["lastSeen"] == 0:
            return False

        return time.monotonic() - device["lastSeen"] < 3

    def getDevices(self):
        devices = []

        for uid, record in self.registered.items():
            device = dict(record)
            packet = self.live.get(uid, {}).get("packet", {})
            device["online"] = self.isOnline(uid)
            device["rssi"] = packet.get("rssi")
            device["imu_ready"] = packet.get("imu_ready", False)
            device["buttons"] = packet.get("buttons", [False, False])

            devices.append(device)

        return devices

    def getPendingDevices(self):
        return [device["packet"] for uid, device in self.live.items()
                if uid not in self.registered
                and device["type"] == "CONTROLLER"
                and self.isOnline(uid)]

    def renameDevice(self, uid, name):
        name = name.strip()

        if not name:
            raise ValueError("Введите название устройства")

        device = self.registered[uid]

        self.repository.update(device, {"name": name})
        device["name"] = name

        self.devicesChanged.emit()