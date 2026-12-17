import time
import numpy as np
from PySide6.QtCore import Qt, QPointF, QTimer, QSettings
from PySide6.QtGui import QPainter, QPen, QColor, QPolygonF
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QListWidget, QMessageBox
from services.TrackingService import rotate
from ui.dialogs.Calibration import Calibration

class ControllerPreview(QWidget):
    def __init__(self, trackingService):
        super().__init__()
        self.trackingService = trackingService
        self.frame = None
        self.seen = 0
        self.setMinimumHeight(170)

        trackingService.frameReceived.connect(self.receive)

        self.timer = QTimer(self)

        self.timer.timeout.connect(self.update)
        self.timer.start(40)

    def receive(self, frame):
        self.frame = frame
        self.seen = time.monotonic()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor('#EFF5F1'))
        f = self.frame

        if not f or f['uid'] not in self.trackingService.members or not f['quaternion'] or time.monotonic()-self.seen > 1:
            painter.setPen(QColor('#60756A'))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Ожидание данных IMU')

            return

        # Восемь углов модели, поворот и проекция на экран.
        vertices = [(-.35,-.7,-.15),(.35,-.7,-.15),(.35,.7,-.15),(-.35,.7,-.15),(-.35,-.7,.15),(.35,-.7,.15),(.35,.7,.15),(-.35,.7,.15)]
        q = np.array(f['quaternion'])
        points = [rotate(q, np.array(v)) for v in vertices]
        cx, cy = self.width()/2, self.height()/2
        scale = min(self.width(),self.height())*.43

        def project(v):
            x,y,z = v

            return QPointF(cx+scale*(x+.5*y), cy-scale*(z+.35*y))

        faces = [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        faces.sort(key=lambda face: sum(points[i][1] - 0.5 * points[i][0] - 0.35 * points[i][2] for i in face), reverse=True)

        for face in faces:
            painter.setPen(QPen(QColor('#427D5D'), 1.5))
            painter.setBrush(QColor('#B7DEC7' if face==(4,5,6,7) else '#80B699'))
            painter.drawPolygon(QPolygonF([project(points[i]) for i in face]))

        painter.setPen(QColor('#285C40'))
        painter.drawText(12, 22, f['role'])
        painter.drawText(12, self.height()-12, 'Кнопки: ' + '   '.join('●' if b else '○' for b in f['buttons']))

class Dashboard(QWidget):
    def __init__(self, deviceService, trackingService, sessionService, integrationService):
        super().__init__()
        self.deviceService = deviceService
        self.trackingService = trackingService
        self.sessionService = sessionService
        self.integrationService = integrationService
        self.packetCount = 0
        self.lastCount = time.monotonic()
        self.setObjectName('Dashboard')

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel('Главная')
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel('Управление устройствами и отслеживание движения')
        subtitle.setObjectName('Muted')
        layout.addWidget(subtitle)

        stats = QHBoxLayout()
        layout.addLayout(stats)

        self.deviceStat = QLabel('0 / 0')

        self.calibrationStat = QLabel('0 / 0')

        self.packetStat = QLabel('0')

        for name, value in [('Устройства онлайн',self.deviceStat),('Калибровка',self.calibrationStat),('Пакеты / с',self.packetStat)]:
            panel = QFrame()
            panel.setObjectName('Panel')

            col = QVBoxLayout(panel)
            col.setContentsMargins(16,10,16,10)

            caption = QLabel(name)
            caption.setObjectName('Muted')
            value.setObjectName('Metric')
            col.addWidget(caption)
            col.addWidget(value)
            stats.addWidget(panel)

        setupPanel = QFrame()
        setupPanel.setObjectName('Panel')

        setupLayout = QHBoxLayout(setupPanel)

        self.setupLabel = QLabel('Конфигурация не выбрана')
        self.setupLabel.setObjectName('Heading')
        setupLayout.addWidget(self.setupLabel,1)

        calibrate = QPushButton('Калибровка')

        calibrate.clicked.connect(self.calibrate)
        setupLayout.addWidget(calibrate)
        layout.addWidget(setupPanel)

        middle = QHBoxLayout()
        layout.addLayout(middle,1)

        previewPanel = QFrame()
        previewPanel.setObjectName('Panel')

        previewLayout = QVBoxLayout(previewPanel)

        heading = QLabel('Ориентация контроллера')
        heading.setObjectName('Heading')
        previewLayout.addWidget(heading)
        previewLayout.addWidget(ControllerPreview(trackingService),1)
        middle.addWidget(previewPanel,3)

        devicePanel = QFrame()
        devicePanel.setObjectName('Panel')

        deviceLayout = QVBoxLayout(devicePanel)

        heading = QLabel('Устройства')
        heading.setObjectName('Heading')
        deviceLayout.addWidget(heading)

        self.devices = QListWidget()
        self.devices.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        deviceLayout.addWidget(self.devices)
        middle.addWidget(devicePanel,2)

        self.status = QLabel('Выберите конфигурацию')
        self.status.setObjectName('Status')
        layout.addWidget(self.status)

        self.sessionButton = QPushButton('Начать сессию')
        self.sessionButton.setObjectName('Primary')
        self.sessionButton.setFixedHeight(54)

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
        online = [d for d in devices if d['online']]
        self.deviceStat.setText(f'{len(online)} / {len(devices)}')
        self.devices.clear()

        for d in sorted(devices,key=lambda d:not d['online']):
            status = '● Онлайн' if d['online'] else '○ Офлайн'

            if d['online'] and d['type']=='CONTROLLER':
                status += '  ·  IMU ' + ('готов' if d['imu_ready'] else 'недоступен')

            self.devices.addItem(d['name']+'\n'+status)

        t = self.trackingService
        total = len(t.members)
        ready = sum(uid in t.referenceReady and self.deviceService.isOnline(uid) for uid in t.members)
        self.calibrationStat.setText(f'{ready} / {total}')
        now = time.monotonic()
        self.packetStat.setText(f'{self.packetCount/max(now-self.lastCount,.001):.0f}')
        self.packetCount = 0
        self.lastCount = now
        self.setupLabel.setText(f'Активная конфигурация: #{t.setupId}' if t.setupId is not None else 'Конфигурация не выбрана')
        recording = self.sessionService.sessionId is not None
        available = total>0 and all(self.deviceService.isOnline(uid) for uid in t.members)
        self.status.setText('Идёт запись сессии' if recording else 'Готово к работе' if ready==total and total else 'Подключите и откалибруйте контроллер')
        self.sessionButton.setEnabled(recording or (available and t.calibration is None))
        self.sessionButton.setText('Завершить сессию' if recording else 'Начать сессию')

    def calibrate(self):
        if self.sessionService.sessionId is not None:
            return

        dialog = Calibration(self.trackingService)
        dialog.exec()
        self.refresh()

    def toggleSession(self):
        if self.sessionService.sessionId is not None:
            self.sessionService.stop()
        elif self.sessionService.start(self.trackingService.setupId):
            settings = QSettings('SmartVR','SmartVR')
            path = settings.value('godot/path','',type=str)

            if path:
                self.integrationService.launchGodot(path)

        self.refresh()

    def showError(self, message):
        QMessageBox.warning(self,'Ошибка',message)
