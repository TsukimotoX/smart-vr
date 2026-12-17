import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from ui.MainWindow import MainWindow

from services.SerialService import SerialService
from services.DeviceService import DeviceService
from services.TrackingService import TrackingService
from services.SessionService import SessionService
from services.IntegrationService import IntegrationService

def main():
    app = QApplication(sys.argv)
    stylePath = Path(__file__).parent / "assets" / "style.qss"
    app.setStyleSheet(stylePath.read_text(encoding="utf-8"))

    serialService = SerialService()
    deviceService = DeviceService(serialService)
    trackingService = TrackingService(deviceService)
    sessionService = SessionService(trackingService)
    integrationService = IntegrationService(trackingService, sessionService)
    window = MainWindow(serialService, deviceService, trackingService, sessionService, integrationService)


    window.show()
    serialService.start()
    exitCode = app.exec()

    sessionService.stop(aborted=True)
    integrationService.close()
    serialService.stop()

    sys.exit(exitCode)

if __name__ == '__main__':
    main()