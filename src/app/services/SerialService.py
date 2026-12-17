import json
import time
import re

import serial
from serial.tools import list_ports
from PySide6.QtCore import QObject, Signal, QTimer

class SerialService(QObject):
    packetReceived = Signal(dict)
    receiverReceived = Signal(dict)
    connectionChanged = Signal(str)
    disconnected = Signal()

    def __init__(self):
        super().__init__()

        self.connection = None
        self.port = ""
        self.manualPort = ""

        self.buffer = b""
        self.receiverReady = False

        self.lastReceiver = 0
        self.nextScan = 0
        self.checkedPorts = {}

        self.timer = QTimer(self)
        self.timer.setInterval(20)

        self.timer.timeout.connect(self.update)

    def start(self):
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self.closePort()

    def getPorts(self):
        return list(list_ports.comports())

    def setPort(self, port=""):
        self.closePort()

        self.manualPort = port
        self.checkedPorts.clear()
        self.nextScan = 0

    def scanPorts(self):
        now = time.monotonic()

        for port in self.getPorts():
            if self.manualPort:
                if port.device != self.manualPort:
                    continue
            elif port.vid != 0x303A:
                continue

            if now < self.checkedPorts.get(port.device, 0):
                continue

            self.checkedPorts[port.device] = now + 5

            if self.openPort(port.device):
                return

    def openPort(self, port):
        try:
            connection = serial.Serial()

            connection.port = port
            connection.baudrate = 115200
            connection.timeout = 0

            connection.dtr = False
            connection.rts = False

            connection.open()

            self.connection = connection
            self.port = port
            self.buffer = b""

            self.receiverReady = False
            self.lastReceiver = time.monotonic()

            return True

        except serial.SerialException:
            return False

    def closePort(self):
        wasReady = self.receiverReady

        if self.connection is not None:
            self.connection.close()

        self.connection = None
        self.port = ""
        self.buffer = b""
        self.receiverReady = False

        if wasReady:
            self.connectionChanged.emit("")
            self.disconnected.emit()

    def update(self):
        now = time.monotonic()

        if self.connection is None:
            if now >= self.nextScan:
                self.nextScan = now + 1
                self.scanPorts()

            return

        try:
            self.readPackets()
        except (OSError, serial.SerialException):
            self.closePort()

            return

        if time.monotonic() - self.lastReceiver > 4:
            self.closePort()

    def readPackets(self):
        size = min(self.connection.in_waiting, 8192)
        self.buffer += self.connection.read(size)

        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            self.parseLine(line)

        if len(self.buffer) > 16384:
            self.buffer = b""

    def parseLine(self, line):
        prefix, separator, payload = line.partition(b" ")

        if prefix not in (b"SMARTVR", b"SMARTVR_RECEIVER"):
            return

        try:
            packet = json.loads(payload)

            if not isinstance(packet, dict):
                return

            uid = packet.get("uid", "")

            if not isinstance(uid, str):
                return

            if not re.fullmatch(r"[0-9A-Fa-f]{12}", uid):
                return

            packet["uid"] = uid.upper()

            if prefix == b"SMARTVR_RECEIVER":
                self.lastReceiver = time.monotonic()

                if not self.receiverReady:
                    self.receiverReady = True
                    self.connectionChanged.emit(self.port)

                self.receiverReceived.emit(packet)
            elif self.receiverReady:
                self.packetReceived.emit(packet)

        except (ValueError, TypeError):
            return