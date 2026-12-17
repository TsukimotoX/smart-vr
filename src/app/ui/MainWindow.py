from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QHBoxLayout, QVBoxLayout, QToolButton, QWidget, QButtonGroup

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

        self.setWindowTitle("SmartVR")
        self.setFixedSize(1280, 720)

        iconsPath = Path(__file__).parent.parent / "assets" / "icons"

        container = QWidget()
        self.setCentralWidget(container)
        root = QHBoxLayout(container)
        
        sidebar = QVBoxLayout()
        root.addLayout(sidebar)

        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        self.navigation = QButtonGroup(self)
        self.navigation.setExclusive(True)

        sections = [
            (Dashboard(deviceService, trackingService, sessionService), "Главная", "home.svg"),
            (Devices(deviceService), "Устройства", "devices.svg"),
            (Setups(deviceService, trackingService, sessionService), "Конфигурации", "setups.svg"),
            (Sessions(sessionService), "Сессии", "sessions.svg"),
            (Settings(), "Настройки", "settings.svg")
        ]

        for index, (page, name, icon) in enumerate(sections):
            button = QToolButton()
            button.setText(name)
            button.setIcon(QIcon(str(iconsPath / icon)))
            button.setIconSize(QSize(32, 32))
            size = int(self.size().height()/len(sections))-5
            button.setFixedSize(size, size)
            button.setObjectName("Navigation")
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            
            sidebar.addWidget(button)
            self.navigation.addButton(button, index)
            self.pages.addWidget(page)

        self.navigation.idClicked.connect(self.pages.setCurrentIndex)
        self.navigation.button(0).setChecked(True)

        sidebar.addStretch()