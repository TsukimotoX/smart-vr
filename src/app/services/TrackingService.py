import time
import sqlite3
from contextlib import closing

import numpy as np
from PySide6.QtCore import QObject, Signal, Slot, QTimer

from data.database import Database

# Формат кватерниона: [x, y, z, w]. Вверх по координате +Z.
def normalize(vector):
    length = np.linalg.norm(vector)

    return vector / length if length > 1e-9 else vector.copy()

def multiply(a, b):
    av, aw = a[:3], a[3]
    bv, bw = b[:3], b[3]

    return np.append(aw * bv + bw * av + np.cross(av, bv), aw * bw - np.dot(av, bv))

def inverse(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])

def rotate(q, vector):
    return multiply(multiply(q, np.append(vector, 0)), inverse(q))[:3]

def initialOrientation(accel):
    a = normalize(accel)
    up = np.array([0., 0., 1.])
    dot = np.dot(a, up)

    if dot < -0.999999:
        return np.array([1., 0., 0., 0.])

    return normalize(np.append(np.cross(a, up), 1 + dot))

def averageOrientation(samples):
    reference = samples[0]
    aligned = [q if np.dot(q, reference) >= 0 else -q for q in samples]

    return normalize(np.mean(aligned, axis=0))

def angleBetween(a, b):
    return np.degrees(2 * np.arccos(np.clip(abs(np.dot(a, b)), 0, 1)))

class TrackingService(QObject):
    frameReceived = Signal(dict)
    calibrationChanged = Signal(dict)
    calibrationFinished = Signal(int)
    errorOccurred = Signal(str)

    def __init__(self, deviceService):
        super().__init__()
        self.devices = deviceService
        self.setupId = None
        self.members = {}
        self.states = {}
        self.calibrations = {}
        self.referenceReady = set()
        self.calibration = None

        self.timer = QTimer(self)
        self.timer.setInterval(100)

        self.timer.timeout.connect(self.updateCalibration)
        self.timer.start()

        deviceService.telemetryReceived.connect(self.handlePacket)

    def setSetup(self, setupId):
        self.cancelCalibration()

        with closing(Database.connect()) as connection:
            rows = connection.execute("SELECT d.hardware_uid, d.id, sd.role FROM SetupDevice sd JOIN Device d ON d.id = sd.device_id WHERE sd.setup_id = ? AND sd.enabled = 1 AND d.type = 'CONTROLLER'", (setupId,)).fetchall()
            calibrationRows = connection.execute("SELECT c.*, d.hardware_uid FROM Calibration c JOIN Device d ON d.id = c.device_id WHERE c.setup_id = ? ORDER BY c.id", (setupId,)).fetchall()

        self.setupId = setupId
        self.members = {r['hardware_uid']: dict(r) for r in rows}
        self.calibrations = {}

        for row in calibrationRows:
            self.calibrations[row['hardware_uid']] = {
                'bias': np.array([row['gyro_bias_' + a] for a in 'xyz']),
                'offset': normalize(np.array([row['orientation_offset_' + a] for a in 'xyzw']))
            }

        # A new filter has no absolute heading. Do not promise persistent yaw.
        self.states.clear()
        self.referenceReady.clear()

    @Slot(dict)
    def handlePacket(self, packet):
        uid = packet['uid']

        if uid not in self.members:
            return

        now = time.monotonic()
        stamp = packet['timestamp_us']
        old = self.states.get(uid)

        if old and stamp == old['stamp']:
            return

        q = None
        reset = False

        if packet['imu_ready']:
            accel = np.array(packet['accel'], dtype=float)
            gyro = np.array(packet['gyro'], dtype=float)

            if np.linalg.norm(accel) > 1e-6:
                dt = (stamp - old['stamp']) / 1e6 if old else 0
                reset = not old or old['q'] is None or not 0 < dt <= 0.25

                if reset:
                    self.referenceReady.discard(uid)
                    q = initialOrientation(accel)
                else:
                    q = old['q'].copy()
                    bias = self.calibrations.get(uid, {}).get('bias', np.zeros(3))
                    omega = gyro - bias

                    # Correct tilt using gravity only when acceleration is plausible.
                    if abs(np.linalg.norm(accel) - 9.80665) < 1.5:
                        expected = rotate(inverse(q), np.array([0., 0., 1.]))
                        omega += 1.5 * np.cross(normalize(accel), expected)

                    q = normalize(q + 0.5 * dt * multiply(q, np.append(omega, 0)))

        if q is None:
            self.referenceReady.discard(uid)

        self.states[uid] = {'q': q, 'stamp': stamp, 'seen': now, 'packet': packet}

        if self.calibration is not None:
            self.collectSample(uid, reset)

        cal = self.calibrations.get(uid)
        orientation = None if q is None else q

        if orientation is not None and cal is not None:
            orientation = normalize(multiply(q, cal['offset']))

        frame = dict(packet)
        frame.update(device_id=self.members[uid]['id'], role=self.members[uid]['role'],
                     quaternion=None if orientation is None else orientation.tolist(),
                     calibrated=cal is not None, reference_ready=uid in self.referenceReady)

        self.frameReceived.emit(frame)

    def startCalibration(self):
        if self.calibration is not None:
            return False

        if self.setupId is None or not self.members:
            self.errorOccurred.emit('Выберите конфигурацию с контроллерами')

            return False

        now = time.monotonic()

        if any(uid not in self.states or self.states[uid]['q'] is None or now - self.states[uid]['seen'] > 0.5 for uid in self.members):
            self.errorOccurred.emit('Все контроллеры должны быть подключены, IMU должна работать')

            return False

        self.calibration = {
            'step': 0, 'started': None, 'samples': {}, 'results': [],
            'message': 'Примите нейтральную позу', 'targets': list(self.members)
        }
        self.updateCalibration()

        return True

    def cancelCalibration(self):
        if self.calibration is not None:
            self.calibration = None
            self.calibrationChanged.emit({'active': False})

    def resetWindow(self, message):
        self.calibration['started'] = None
        self.calibration['samples'].clear()
        self.calibration['message'] = message

    def collectSample(self, uid, reset):
        c = self.calibration

        if uid not in c['targets']:
            return

        state = self.states[uid]
        p = state['packet']
        q = state['q']

        if q is None or reset:
            self.resetWindow('Ожидание стабильных данных')

            return

        gyro = np.array(p['gyro'], dtype=float)
        accel = np.array(p['accel'], dtype=float)

        # Allow small hand movements. Tune thresholds with real hardware.
        bias = self.calibrations.get(uid, {}).get('bias', np.zeros(3))

        if np.linalg.norm(gyro - bias) > 0.10 or abs(np.linalg.norm(accel) - 9.80665) > 0.7:
            self.resetWindow('Обнаружено движение')

            return

        if c['step'] > 0:
            previous = c['results'][-1][uid]['q']

            if angleBetween(previous, q) < 25:
                self.resetWindow('Перейдите в следующую позу')

                return

        samples = c['samples'].setdefault(uid, [])

        if samples and angleBetween(samples[0][0], q) > 8:
            self.resetWindow('Положение изменилось')

            return

        samples.append((q.copy(), gyro.copy()))

        # Start common dwell only after all devices have stable samples.
        if c['started'] is None and all(c['samples'].get(x) for x in c['targets']):
            c['started'] = time.monotonic()
            c['message'] = 'Удерживайте положение'

            for target in c['targets']:
                c['samples'][target] = c['samples'][target][-1:]

    def updateCalibration(self):
        c = self.calibration

        if c is None:
            return

        now = time.monotonic()

        if any(uid not in self.states or now - self.states[uid]['seen'] > 0.5
               or self.states[uid]['q'] is None for uid in c['targets']):
            self.resetWindow('Ожидание контроллеров')

        elapsed = now - c['started'] if c['started'] is not None else 0

        if elapsed >= 7:
            # Require actual samples, not just a timer running on the PC.
            if any(len(c['samples'].get(uid, [])) < 100 for uid in c['targets']):
                self.resetWindow('Недостаточно измерений')
                elapsed = 0
            else:
                result = {}

                for uid in c['targets']:
                    samples = c['samples'][uid]
                    result[uid] = { 'q': averageOrientation([s[0] for s in samples]), 'bias': np.mean([s[1] for s in samples], axis=0) }

                c['results'].append(result)

                if c['step'] == 2:
                    self.saveCalibration()

                    return

                c['step'] += 1
                self.resetWindow('Примите следующую позу')
                elapsed = 0

        self.calibrationChanged.emit({
            'active': True, 'step': c['step'], 'remaining': max(0., 7 - elapsed),
            'progress': min(1., elapsed / 7), 'message': c['message']
        })

    def saveCalibration(self):
        c = self.calibration
        setupId = self.setupId
        values = {}

        for uid in c['targets']:
            values[uid] = {
                'bias': np.mean([stage[uid]['bias'] for stage in c['results']], axis=0),
                'offset': inverse(c['results'][0][uid]['q'])
            }

        try:
            with closing(Database.connect()) as connection, connection:
                for uid, cal in values.items():
                    deviceId = self.members[uid]['id']
                    connection.execute('DELETE FROM Calibration WHERE setup_id=? AND device_id=?',
                                       (setupId, deviceId))

                    connection.execute('''
                        INSERT INTO Calibration (
                            setup_id, device_id, gyro_bias_x, gyro_bias_y, gyro_bias_z,
                            accel_bias_x, accel_bias_y, accel_bias_z,
                            orientation_offset_x, orientation_offset_y,
                            orientation_offset_z, orientation_offset_w, created_at
                        ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, ?, ?, ?, ?, ?)
                    ''', (setupId, deviceId, *cal['bias'].tolist(),
                          *cal['offset'].tolist(), int(time.time())))
        except (OSError, sqlite3.Error) as error:
            self.cancelCalibration()
            self.errorOccurred.emit(f'Не удалось сохранить калибровку: {error}')

            return

        self.calibrations.update(values)
        self.referenceReady.update(values)
        self.calibration = None
        self.calibrationChanged.emit({'active': False, 'completed': True})
        self.calibrationFinished.emit(setupId)