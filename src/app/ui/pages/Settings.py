from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QSpinBox,QPushButton,QFrame,QComboBox,QCheckBox,QFileDialog,QMessageBox

class Settings(QWidget):
    def __init__(self,serialService,integrationService,sessionService):
        super().__init__()
        self.serialService = serialService
        self.integrationService = integrationService
        self.sessionService = sessionService

        self.settings = QSettings('SmartVR','SmartVR')
        self.setObjectName('Settings')

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel('Настройки')
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel('Подключение, передача данных и запуск демонстрации')
        subtitle.setObjectName('Muted')
        layout.addWidget(subtitle)

        usbPanel = QFrame()
        usbPanel.setObjectName('Panel')

        usbLayout = QVBoxLayout(usbPanel)

        heading = QLabel('USB-приёмник')
        heading.setObjectName('Heading')
        usbLayout.addWidget(heading)

        ports = QHBoxLayout()

        self.port = QComboBox()
        self.port.setEditable(True)
        ports.addWidget(self.port,1)

        scan = QPushButton('Обновить порты')

        scan.clicked.connect(self.scan)
        ports.addWidget(scan)
        usbLayout.addLayout(ports)
        self.scan()
        self.port.setEditText(self.settings.value('serial/port','',type=str))

        hint = QLabel('Пустое поле — автоматический поиск. Скорость: 115200 бод.')
        hint.setObjectName('Muted')
        usbLayout.addWidget(hint)
        layout.addWidget(usbPanel)

        godotPanel = QFrame()
        godotPanel.setObjectName('Panel')

        godotLayout = QVBoxLayout(godotPanel)

        heading = QLabel('Виртуальное пространство · Godot')
        heading.setObjectName('Heading')
        godotLayout.addWidget(heading)

        form = QFormLayout()

        self.udp = QSpinBox()
        self.udp.setRange(1,65535)
        self.udp.setValue(self.settings.value('udp/port',9876,type=int))
        form.addRow('UDP · 127.0.0.1',self.udp)

        pathLayout = QHBoxLayout()

        self.godot = QLineEdit(self.settings.value('godot/path','',type=str))
        self.godot.setPlaceholderText('Путь к экспортированному EXE')
        pathLayout.addWidget(self.godot,1)

        browse = QPushButton('Обзор')

        browse.clicked.connect(self.browse)
        pathLayout.addWidget(browse)
        form.addRow('Приложение',pathLayout)
        godotLayout.addLayout(form)
        layout.addWidget(godotPanel)

        mqttPanel = QFrame()
        mqttPanel.setObjectName('Panel')

        mqttLayout = QVBoxLayout(mqttPanel)

        heading = QLabel('MQTT · дополнительная интеграция')
        heading.setObjectName('Heading')
        mqttLayout.addWidget(heading)

        self.enabled = QCheckBox('Передавать телеметрию через MQTT')
        self.enabled.setChecked(self.settings.value('mqtt/enabled',False,type=bool))
        mqttLayout.addWidget(self.enabled)

        form = QFormLayout()

        self.host = QLineEdit(self.settings.value('mqtt/host','localhost',type=str))

        self.mqttPort = QSpinBox()
        self.mqttPort.setRange(1,65535)
        self.mqttPort.setValue(self.settings.value('mqtt/port',1883,type=int))
        form.addRow('Брокер',self.host)
        form.addRow('Порт',self.mqttPort)
        mqttLayout.addLayout(form)

        hint = QLabel('Для USB и локальной демонстрации MQTT не нужен.')
        hint.setObjectName('Muted')
        mqttLayout.addWidget(hint)
        layout.addWidget(mqttPanel)
        layout.addStretch()

        self.status = QLabel('')
        self.status.setObjectName('Status')
        layout.addWidget(self.status)

        save = QPushButton('Сохранить настройки')
        save.setObjectName('Primary')

        save.clicked.connect(self.saveSettings)
        layout.addWidget(save)

    def scan(self):
        current = self.port.currentText()
        self.port.clear()
        self.port.addItem('')

        for port in self.serialService.getPorts():
            self.port.addItem(port.device)

        self.port.setEditText(current)

    def browse(self):
        path,_ = QFileDialog.getOpenFileName(self,'Выберите Godot EXE','','Приложение (*.exe);;Все файлы (*)')

        if path:
            self.godot.setText(path)

    def saveSettings(self):
        if self.sessionService.sessionId is not None:
            QMessageBox.information(self,'Настройки','Сначала завершите сессию')

            return

        port = self.port.currentText().strip()

        if self.serialService.manualPort!=port:
            self.serialService.setPort(port)

        self.integrationService.setUDP(True,self.udp.value())
        self.integrationService.stopMQTT()

        if self.enabled.isChecked():
            self.integrationService.startMQTT(self.host.text().strip() or 'localhost',self.mqttPort.value())

        for key,value in [('serial/port',port),('udp/port',self.udp.value()),('godot/path',self.godot.text().strip()),('mqtt/enabled',self.enabled.isChecked()),('mqtt/host',self.host.text().strip() or 'localhost'),('mqtt/port',self.mqttPort.value())]:
            self.settings.setValue(key,value)

        self.settings.sync()
        self.status.setText('Настройки сохранены')
