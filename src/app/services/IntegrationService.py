import json
import socket
import subprocess
from pathlib import Path
from PySide6.QtCore import QObject, Signal, Slot

class IntegrationService(QObject):
    errorOccurred = Signal(str)

    def __init__(self, trackingService, sessionService):
        super().__init__()
        self.sessions = sessionService
        self.udpEnabled = True
        self.udpAddress = ('127.0.0.1', 9876)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setblocking(False)
        self.mqtt = None
        self.godotProcess = None
        self.udpFailed = False

        trackingService.frameReceived.connect(self.publish)
        sessionService.sessionFinished.connect(self.closeGodot)

    @Slot(dict)
    def publish(self, frame):
        if self.sessions.sessionId is not None and self.udpEnabled and not self.udpFailed:
            message = {
                'uid': frame['uid'], 'role': frame['role'],
                'timestamp_us': frame['timestamp_us'],
                'quaternion': frame['quaternion'], 'buttons': frame['buttons'],
                'imu_ready': frame['imu_ready'], 'calibrated': frame['calibrated'],
                'reference_ready': frame['reference_ready']
            }

            try:
                self.socket.sendto(json.dumps(message).encode('utf-8'), self.udpAddress)
            except BlockingIOError:
                pass  # Skip a frame rather than block the Qt event loop.
            except OSError as error:
                self.udpFailed = True
                self.errorOccurred.emit(f'UDP: {error}')

        if self.mqtt is not None and self.mqtt.is_connected():
            self.mqtt.publish(f"smartvr/telemetry/{frame['uid']}", json.dumps(frame), qos=0)

    def setUDP(self, enabled, port=9876):
        if not 1 <= int(port) <= 65535:
            raise ValueError('Некорректный UDP-порт')

        self.udpEnabled = enabled
        self.udpAddress = ('127.0.0.1', int(port))
        self.udpFailed = False

    def startMQTT(self, host, port=1883):
        self.stopMQTT()
        client = None

        try:
            import paho.mqtt.client as mqtt
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            client.connect_async(host, int(port), 30)
            client.loop_start()
            self.mqtt = client

            return True
        except (ImportError, OSError, ValueError) as error:
            if client is not None:
                client.loop_stop()

            self.errorOccurred.emit(f'MQTT: {error}')

            return False

    def stopMQTT(self):
        if self.mqtt is not None:
            self.mqtt.disconnect()
            self.mqtt.loop_stop()
            self.mqtt = None

    def launchGodot(self, executable):
        if self.godotProcess is not None and self.godotProcess.poll() is None:
            return True

        try:
            path = Path(executable).resolve()

            if not path.is_file():
                raise FileNotFoundError(f'Godot EXE не найден: {path}')

            self.godotProcess = subprocess.Popen([str(path)], cwd=str(path.parent))

            return True
        except (OSError, ValueError) as error:
            self.errorOccurred.emit(str(error))

            return False

    @Slot(int)
    def closeGodot(self, sessionId=0):
        if self.godotProcess is not None:
            if self.godotProcess.poll() is None:
                try:
                    self.godotProcess.terminate()
                except OSError as error:
                    self.errorOccurred.emit(str(error))

            self.godotProcess = None

    def close(self):
        self.closeGodot()
        self.stopMQTT()
        self.socket.close()