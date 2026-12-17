from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QProgressBar

class Calibration(QDialog):
    def __init__(self, trackingService):
        super().__init__()
        self.trackingService = trackingService
        self.poses = ["Опустите руки", "Вытяните руки вперёд", "Разведите руки в стороны"]
        self.posesPath = Path(__file__).parent.parent.parent / "assets" / "poses"

        self.setWindowTitle("Калибровка")
        self.setFixedSize(450, 500)

        layout = QVBoxLayout(self)

        self.title = QLabel("Калибровка контроллеров")
        self.title.setObjectName("PageTitle")
        layout.addWidget(self.title)

        self.instruction = QLabel()
        self.instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.instruction)

        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image, 1)

        self.status = QLabel("Нажмите «Начать»")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        self.startButton = QPushButton("Начать")
        self.startButton.setObjectName("Primary")

        self.startButton.clicked.connect(self.start)
        layout.addWidget(self.startButton)

        self.trackingService.calibrationChanged.connect(self.refresh)

        self.showPose(0)

    def showPose(self, step):
        self.instruction.setText(self.poses[step])

        pixmap = QPixmap(str(self.posesPath / f"{step}.svg"))
        self.image.setPixmap(pixmap.scaled(240, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def start(self):
        if self.trackingService.startCalibration():
            self.startButton.setEnabled(False)

    def refresh(self, state):
        if not state["active"]:
            if state.get("completed"):
                self.accept()
            else:
                self.startButton.setEnabled(True)

            return

        self.showPose(state["step"])

        self.status.setText(f'{state["message"]}\nОсталось: {state["remaining"]:.1f} сек.')
        self.progress.setValue(int(state["progress"] * 100))

    def closeEvent(self, event):
        self.trackingService.cancelCalibration()
        super().closeEvent(event)

    def reject(self):
        self.trackingService.cancelCalibration()
        super().reject()