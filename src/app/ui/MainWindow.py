from pathlib import Path
from PySide6.QtCore import Qt, QSize, QSettings
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QHBoxLayout, QVBoxLayout, QToolButton, QWidget, QButtonGroup, QFrame, QLabel, QMessageBox
from ui.pages.Dashboard import Dashboard
from ui.pages.Devices import Devices
from ui.pages.Setups import Setups
from ui.pages.Sessions import Sessions
from ui.pages.Settings import Settings

class MainWindow(QMainWindow):
    def __init__(self, serialService, deviceService, trackingService, sessionService, integrationService):
        super().__init__()
        self.serialService = serialService
        self.deviceService = deviceService
        self.trackingService = trackingService
        self.sessionService = sessionService
        self.integrationService = integrationService
        self.setWindowTitle('SmartVR Desktop')
        self.resize(1280, 720)
        self.setMinimumSize(1000, 650)
        iconsPath = Path(__file__).parent.parent / 'assets' / 'icons'
        container = QWidget()
        container.setObjectName('Content')
        self.setCentralWidget(container)

        root = QHBoxLayout(container)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(18)

        sidebar = QFrame()
        sidebar.setObjectName('Sidebar')

        side = QVBoxLayout(sidebar)
        side.setContentsMargins(9, 12, 9, 12)
        side.setSpacing(4)

        brand = QLabel('SmartVR')
        brand.setObjectName('Brand')
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(brand)
        root.addWidget(sidebar)

        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        self.navigation = QButtonGroup(self)
        self.navigation.setExclusive(True)
        sections = [
            (Dashboard(deviceService, trackingService, sessionService, integrationService), 'Главная', 'home.svg'),
            (Devices(deviceService), 'Устройства', 'devices.svg'),
            (Setups(deviceService, trackingService, sessionService), 'Конфигурации', 'setups.svg'),
            (Sessions(sessionService), 'Сессии', 'sessions.svg'),
            (Settings(serialService, integrationService, sessionService), 'Настройки', 'settings.svg')
        ]

        for index, (page, name, icon) in enumerate(sections):
            button = QToolButton()
            button.setText(name)
            button.setIcon(QIcon(str(iconsPath / icon)))
            button.setIconSize(QSize(28, 28))
            button.setFixedSize(116, 92)
            button.setObjectName('Navigation')
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            side.addWidget(button)
            self.navigation.addButton(button, index)
            self.pages.addWidget(page)

        self.navigation.idClicked.connect(self.pages.setCurrentIndex)
        self.navigation.button(0).setChecked(True)
        side.addStretch()

        self.usb = QLabel('USB: ожидание')
        self.usb.setObjectName('Muted')
        self.usb.setWordWrap(True)
        side.addWidget(self.usb)

        serialService.connectionChanged.connect(self.usbChanged)
        integrationService.errorOccurred.connect(self.showError)

        settings = QSettings('SmartVR', 'SmartVR')
        serialService.setPort(settings.value('serial/port', '', type=str))
        integrationService.setUDP(True, settings.value('udp/port', 9876, type=int))

        if settings.value('mqtt/enabled', False, type=bool):
            integrationService.startMQTT(settings.value('mqtt/host', 'localhost', type=str), settings.value('mqtt/port',1883,type=int))

    def usbChanged(self, port):
        self.usb.setText('USB: ' + (port or 'ожидание'))

    def showError(self, message):
        self.statusBar().showMessage(message, 8000)

    def closeEvent(self, event):
        if not self.sessionService.stop(aborted=True):
            QMessageBox.warning(self, 'Ошибка', 'Сессия не сохранена. Повторите завершение.')
            event.ignore()

            return

        event.accept()
