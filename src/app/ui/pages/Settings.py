from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit, QSpinBox, QPushButton

class Settings(QWidget):
    def __init__(self):
        super().__init__()

        self.setObjectName("Settings")
        self.settings = QSettings("SmartVR", "SmartVR")

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.objectName()))

        form = QFormLayout()
        layout.addLayout(form)

        self.host = QLineEdit(self.settings.value("mqtt/host", "localhost", type=str))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(self.settings.value("mqtt/port", 1883, type=int))

        form.addRow("MQTT Broker", self.host)
        form.addRow("MQTT Port", self.port)

        button = QPushButton("Сохранить")
        button.clicked.connect(self.saveSettings)
        layout.addWidget(button)

        layout.addWidget(QLabel("*USB-приёмник работает и без брокера, не имею понятия что делать с MQTT мне."))
        layout.addStretch()

    def saveSettings(self):
        self.settings.setValue("mqtt/host", self.host.text().strip() or "localhost")
        self.settings.setValue("mqtt/port", self.port.value())
        self.settings.sync()
