import sqlite3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QInputDialog, QMessageBox

class Devices(QWidget):
    def __init__(self, deviceService):
        super().__init__()
        self.deviceService = deviceService
        self.devices = []
        self.setObjectName('Devices')

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel('Устройства')
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel('Обнаруженные и зарегистрированные устройства')
        subtitle.setObjectName('Muted')
        layout.addWidget(subtitle)

        self.summary = QLabel()
        self.summary.setObjectName('Heading')
        layout.addWidget(self.summary)

        self.cards = QListWidget()
        self.cards.setViewMode(QListWidget.ViewMode.IconMode)
        self.cards.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.cards.setMovement(QListWidget.Movement.Static)
        self.cards.setWrapping(True)
        self.cards.setSpacing(7)
        self.cards.setWordWrap(True)
        layout.addWidget(self.cards,1)

        controls = QHBoxLayout()
        layout.addLayout(controls)

        self.registerButton = QPushButton('Зарегистрировать')
        self.registerButton.setObjectName('Primary')

        self.registerButton.clicked.connect(self.registerDevice)
        controls.addWidget(self.registerButton)

        self.renameButton = QPushButton('Переименовать')

        self.renameButton.clicked.connect(self.renameDevice)
        controls.addWidget(self.renameButton)

        self.cards.currentItemChanged.connect(self.selectionChanged)
        deviceService.devicesChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        from PySide6.QtCore import QSize
        current = self.cards.currentItem()
        selected = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.devices = self.deviceService.getDevices()

        for packet in self.deviceService.getPendingDevices():
            self.devices.append({'hardware_uid':packet['uid'],'name':'Новый контроллер','online':True,'type':'CONTROLLER','firmware_version':packet.get('firmware_version'),'rssi':packet.get('rssi'),'imu_ready':packet.get('imu_ready'),'pending':True})

        self.cards.clear()
        self.summary.setText(f"В сети: {sum(d['online'] for d in self.devices)}   ·   Всего: {len(self.devices)}")
        types = {'CONTROLLER':'Контроллер','RECEIVER':'USB-приёмник','SMARTPHONE':'Смартфон'}

        for d in sorted(self.devices,key=lambda d:(not d.get('pending',False),not d['online'],d['name'])):
            status = '● Ожидает регистрации' if d.get('pending') else '● Онлайн' if d['online'] else '○ Офлайн'
            imu = ('IMU: '+('готов' if d['imu_ready'] else 'не готов')) if d['type']=='CONTROLLER' and d['online'] else ''
            signal = f"RSSI: {d['rssi']} dBm" if d['online'] and d.get('rssi') is not None else ''
            item = QListWidgetItem(f"{d['name']}\n{types.get(d['type'],d['type'])}  ·  {status}\n{d['hardware_uid']}\nВерсия: {d.get('firmware_version') or '—'}\n{imu}   {signal}")
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            item.setSizeHint(QSize(290,130))
            item.setData(Qt.ItemDataRole.UserRole,d['hardware_uid'])
            self.cards.addItem(item)

            if d['hardware_uid']==selected:
                self.cards.setCurrentItem(item)

        self.selectionChanged()

    def selected(self):
        item = self.cards.currentItem()

        if item is not None:
            uid = item.data(Qt.ItemDataRole.UserRole)

            for device in self.devices:
                if device['hardware_uid']==uid:
                    return device

        return None

    def selectionChanged(self,*args):
        device = self.selected()
        self.registerButton.setEnabled(bool(device and device.get('pending')))
        self.renameButton.setEnabled(bool(device and not device.get('pending')))

    def registerDevice(self):
        device = self.selected()

        if not device or not device.get('pending'):
            return

        name, accepted = QInputDialog.getText(self,'Регистрация','Название:',text='Контроллер '+device['hardware_uid'][-4:])

        if accepted:
            try:
                self.deviceService.registerDevice(device['hardware_uid'],name)
            except (ValueError,sqlite3.Error,OSError,KeyError) as error:
                QMessageBox.warning(self,'Ошибка',str(error))

    def renameDevice(self):
        device = self.selected()

        if not device or device.get('pending'):
            return

        name, accepted = QInputDialog.getText(self,'Переименование','Название:',text=device['name'])

        if accepted:
            try:
                self.deviceService.renameDevice(device['hardware_uid'],name)
            except (ValueError,sqlite3.Error,OSError) as error:
                QMessageBox.warning(self,'Ошибка',str(error))
