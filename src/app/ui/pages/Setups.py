import sqlite3
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QInputDialog, QMessageBox, QListWidget, QFrame
from data.repos.TableRepo import TableRepository
from ui.dialogs.Calibration import Calibration

class Setups(QWidget):
    def __init__(self, deviceService, trackingService, sessionService):
        super().__init__()
        self.deviceService = deviceService
        self.trackingService = trackingService
        self.sessionService = sessionService
        self.setupRepo = TableRepository('VRSetup',createTime=('created_at','updated_at'),updateTime=('updated_at',))
        self.memberRepo = TableRepository('SetupDevice',keys=('setup_id','device_id'))
        self.setObjectName('Setups')

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel('Конфигурации')
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel('Состав устройств и их назначение в виртуальном пространстве')
        subtitle.setObjectName('Muted')
        layout.addWidget(subtitle)

        top = QFrame()
        top.setObjectName('Panel')

        topLayout = QVBoxLayout(top)
        topLayout.setContentsMargins(16,14,16,14)

        heading = QLabel('Выбор конфигурации')
        heading.setObjectName('Heading')
        topLayout.addWidget(heading)

        controls = QHBoxLayout()

        self.setupBox = QComboBox()
        controls.addWidget(self.setupBox,1)

        create = QPushButton('Создать новую')

        create.clicked.connect(self.createSetup)
        controls.addWidget(create)
        topLayout.addLayout(controls)

        self.activeLabel = QLabel('Нет активной конфигурации')
        self.activeLabel.setObjectName('Status')
        topLayout.addWidget(self.activeLabel)
        layout.addWidget(top)

        middle = QHBoxLayout()
        layout.addLayout(middle,1)

        memberPanel = QFrame()
        memberPanel.setObjectName('Panel')

        memberLayout = QVBoxLayout(memberPanel)

        heading = QLabel('Состав конфигурации')
        heading.setObjectName('Heading')
        memberLayout.addWidget(heading)

        self.members = QListWidget()
        memberLayout.addWidget(self.members,1)

        remove = QPushButton('Убрать выбранное устройство')

        remove.clicked.connect(self.removeDevice)
        memberLayout.addWidget(remove)
        middle.addWidget(memberPanel,3)

        assignPanel = QFrame()
        assignPanel.setObjectName('Panel')

        assignLayout = QVBoxLayout(assignPanel)
        assignLayout.setContentsMargins(16,14,16,14)

        heading = QLabel('Назначение роли')
        heading.setObjectName('Heading')
        assignLayout.addWidget(heading)
        assignLayout.addWidget(QLabel('Устройство'))

        self.deviceBox = QComboBox()
        assignLayout.addWidget(self.deviceBox)
        assignLayout.addWidget(QLabel('Роль'))

        self.roleBox = QComboBox()
        self.roleBox.addItem('Правый контроллер','RIGHT_CONTROLLER')
        self.roleBox.addItem('Левый контроллер','LEFT_CONTROLLER')
        self.roleBox.addItem('Трекер','TRACKER')
        assignLayout.addWidget(self.roleBox)

        assign = QPushButton('Назначить')
        assign.setObjectName('Primary')

        assign.clicked.connect(self.assignDevice)
        assignLayout.addWidget(assign)

        hint = QLabel('Для демонстрации достаточно одного рабочего контроллера. Добавлять отключённые устройства не нужно.')
        hint.setObjectName('Muted')
        hint.setWordWrap(True)
        assignLayout.addWidget(hint)
        assignLayout.addStretch()
        middle.addWidget(assignPanel,2)

        bottom = QHBoxLayout()

        activate = QPushButton('Активировать конфигурацию')
        activate.setObjectName('Primary')

        activate.clicked.connect(self.activateSetup)
        bottom.addWidget(activate,2)

        calibration = QPushButton('Калибровка')

        calibration.clicked.connect(self.openCalibration)
        bottom.addWidget(calibration,1)
        layout.addLayout(bottom)

        self.setupBox.currentIndexChanged.connect(self.loadMembers)
        self.trackingService.errorOccurred.connect(self.showError)
        self.loadSetups()

    def showEvent(self,event):
        super().showEvent(event)
        self.deviceBox.clear()

        for device in self.deviceService.getDevices():
            if device['type']=='CONTROLLER':
                self.deviceBox.addItem(device['name'],device['id'])

        self.loadMembers()

    def loadSetups(self):
        selected = self.setupBox.currentData()
        self.setupBox.clear()

        for setup in self.setupRepo.getAll():
            self.setupBox.addItem(setup['name'],setup['id'])

        if self.setupBox.findData(selected)>=0:
            self.setupBox.setCurrentIndex(self.setupBox.findData(selected))

        self.loadMembers()

    def loadMembers(self):
        self.members.clear()
        self.memberRows = []
        setupId = self.setupBox.currentData()
        roles = {'RIGHT_CONTROLLER':'Правая рука','LEFT_CONTROLLER':'Левая рука','TRACKER':'Трекер','HMD':'Гарнитура','RECEIVER':'Приёмник'}

        for member in self.memberRepo.getAll():
            if member['setup_id']!=setupId or not member['enabled']:
                continue

            for d in self.deviceService.getDevices():
                if d['id']==member['device_id']:
                    self.memberRows.append(member)
                    self.members.addItem(d['name']+'\n'+roles.get(member['role'],member['role'])+'  ·  '+('Онлайн' if d['online'] else 'Офлайн'))

        active = self.trackingService.setupId
        index = self.setupBox.findData(active)
        self.activeLabel.setText('Активна: '+self.setupBox.itemText(index) if index>=0 else 'Нет активной конфигурации')

    def createSetup(self):
        name, accepted = QInputDialog.getText(self,'Конфигурация','Название:')

        if not accepted or not name.strip():
            return

        try:
            setupId = self.setupRepo.create({'name':name.strip()})
            self.loadSetups()
            self.setupBox.setCurrentIndex(self.setupBox.findData(setupId))
        except (sqlite3.Error,OSError) as error:
            self.showError(str(error))

    def assignDevice(self):
        if self.sessionService.sessionId is not None:
            return

        setupId = self.setupBox.currentData()
        deviceId = self.deviceBox.currentData()
        role = self.roleBox.currentData()

        if setupId is None or deviceId is None:
            return

        try:
            existing = None

            for member in self.memberRepo.getAll():
                if member['setup_id']!=setupId:
                    continue

                if member['device_id']==deviceId:
                    existing = member
                elif member['role']==role and role!='TRACKER' and member['enabled']:
                    self.showError('Роль уже занята')

                    return

            if existing is None:
                self.memberRepo.create({'setup_id':setupId,'device_id':deviceId,'role':role,'enabled':1})
            else:
                self.memberRepo.update(existing,{'role':role,'enabled':1})

            if self.trackingService.setupId==setupId:
                self.trackingService.setSetup(setupId)

            self.loadMembers()
        except (sqlite3.Error,OSError) as error:
            self.showError(str(error))

    def removeDevice(self):
        if self.sessionService.sessionId is not None:
            return

        index = self.members.currentRow()

        if not 0<=index<len(self.memberRows):
            return

        try:
            self.memberRepo.update(self.memberRows[index],{'enabled':0})

            if self.trackingService.setupId==self.setupBox.currentData():
                self.trackingService.setSetup(self.setupBox.currentData())

            self.loadMembers()
        except (sqlite3.Error,OSError) as error:
            self.showError(str(error))

    def activateSetup(self):
        if self.sessionService.sessionId is not None:
            return

        setupId = self.setupBox.currentData()

        if setupId is None:
            return

        try:
            if self.trackingService.setupId!=setupId:
                self.trackingService.setSetup(setupId)

            self.loadMembers()
        except (sqlite3.Error,OSError) as error:
            self.showError(str(error))

    def openCalibration(self):
        if self.sessionService.sessionId is not None:
            return

        self.activateSetup()
        dialog = Calibration(self.trackingService)
        dialog.exec()

    def showError(self,message):
        QMessageBox.warning(self,'Ошибка',message)
