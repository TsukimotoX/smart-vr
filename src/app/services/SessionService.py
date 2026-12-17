import sqlite3
import time
from contextlib import closing

from PySide6.QtCore import QObject, Signal, Slot, QTimer
from data.database import Database

class SessionService(QObject):
    sessionStarted = Signal(int)
    sessionFinished = Signal(int)
    statsChanged = Signal(dict)
    errorOccurred = Signal(str)

    def __init__(self, trackingService):
        super().__init__()
        self.tracking = trackingService
        self.sessionId = None
        self.setupId = None
        self.members = set()
        self.telemetry = []
        self.events = []
        self.previous = {}
        self.started = 0
        self.packetCount = 0
        self.eventCount = 0
        self.lostCount = 0
        self.failed = False

        self.timer = QTimer(self)
        self.timer.setInterval(250)

        self.timer.timeout.connect(self.update)
        trackingService.frameReceived.connect(self.record)

    def start(self, setupId):
        if self.sessionId is not None:
            return False

        if setupId is None or setupId != self.tracking.setupId or not self.tracking.members:
            self.errorOccurred.emit('Выберите активную конфигурацию с контроллерами')

            return False

        try:
            with closing(Database.connect()) as connection, connection:
                cursor = connection.execute("INSERT INTO Session (setup_id, started_at, status) VALUES (?, ?, 'ACTIVE')", (setupId, int(time.time())))
                sessionId = cursor.lastrowid
        except (sqlite3.Error, OSError) as error:
            self.errorOccurred.emit(str(error))

            return False

        self.sessionId = sessionId
        self.setupId = setupId
        self.members = {m['id'] for m in self.tracking.members.values()}
        self.telemetry.clear()
        self.events.clear()
        self.previous.clear()
        self.packetCount = self.eventCount = self.lostCount = 0
        self.failed = False
        self.started = time.monotonic()
        self.timer.start()
        self.sessionStarted.emit(sessionId)

        return True

    @Slot(dict)
    def record(self, frame):
        if self.sessionId is None or self.failed or frame['device_id'] not in self.members:
            return

        deviceId = frame['device_id']
        stamp = frame['timestamp_us']
        sequence = frame['sequence']
        buttons = frame['buttons']
        previous = self.previous.get(deviceId)

        if previous is not None and stamp > previous['stamp']:
            delta = (sequence - previous['sequence']) % (2 ** 32)

            if delta == 0 or delta > 2 ** 31:
                return  # Duplicate or out-of-order packet.

            self.lostCount += delta - 1

            # Do not invent transitions across a large interruption.
            if stamp - previous['stamp'] <= 500000:
                for i, pressed in enumerate(buttons):
                    if pressed != previous['buttons'][i]:
                        self.events.append((self.sessionId, deviceId, stamp, f'BUTTON_{i + 1}',
                                            'PRESS' if pressed else 'RELEASE', int(pressed)))

                        self.eventCount += 1

        self.previous[deviceId] = {'stamp': stamp, 'sequence': sequence, 'buttons': list(buttons)}
        self.packetCount += 1

        if frame['imu_ready'] and frame['quaternion'] is not None:
            self.telemetry.append((self.sessionId, deviceId, stamp, sequence, *frame['accel'], *frame['gyro'], *frame['quaternion']))

        if len(self.telemetry) + len(self.events) >= 500:
            self.flush()

    def flush(self):
        if not self.telemetry and not self.events:
            return True

        try:
            with closing(Database.connect()) as connection, connection:
                connection.executemany('''
                    INSERT INTO Telemetry (
                        session_id, device_id, timestamp_us, sequence_no,
                        accel_x, accel_y, accel_z, gyro_x, gyro_y, gyro_z,
                        quat_x, quat_y, quat_z, quat_w
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', self.telemetry)
                connection.executemany("INSERT INTO InputEvent (session_id, device_id, timestamp_us, control_code, event_type, value) VALUES (?, ?, ?, ?, ?, ?)", self.events)
        except (sqlite3.Error, OSError) as error:
            self.failed = True
            self.timer.stop()
            self.errorOccurred.emit(f'Запись приостановлена: {error}')

            return False

        self.telemetry.clear()
        self.events.clear()

        return True

    def update(self):
        if self.flush():
            self.statsChanged.emit(self.getStats())

    def getStats(self):
        return {'session_id': self.sessionId, 'packets': self.packetCount,
                'events': self.eventCount, 'lost': self.lostCount,
                'seconds': time.monotonic() - self.started if self.sessionId is not None else 0,
                'failed': self.failed}

    def stop(self, aborted=False):
        if self.sessionId is None:
            return True

        sessionId = self.sessionId

        # If storage failed, keep the pending batch and let the user retry stop.
        if not self.flush():
            return False

        try:
            with closing(Database.connect()) as connection, connection:
                connection.execute('UPDATE Session SET ended_at=?, status=? WHERE id=?', (int(time.time()), 'ABORTED' if aborted or self.failed else 'FINISHED', sessionId))
        except (sqlite3.Error, OSError) as error:
            self.failed = True
            self.timer.stop()
            self.errorOccurred.emit(str(error))

            return False

        self.timer.stop()
        self.sessionId = None
        self.setupId = None
        self.members.clear()
        self.sessionFinished.emit(sessionId)

        return True

    def getHistory(self):
        with closing(Database.connect()) as connection:
            rows = connection.execute('''
                SELECT s.*, v.name AS setup_name,
                    (SELECT COUNT(*) FROM Telemetry t WHERE t.session_id=s.id) AS samples,
                    (SELECT COUNT(*) FROM InputEvent e WHERE e.session_id=s.id) AS events
                FROM Session s JOIN VRSetup v ON v.id=s.setup_id
                ORDER BY s.started_at DESC, s.id DESC
            ''').fetchall()

        return [dict(row) for row in rows]