from data.repos.DevicesRepo import DeviceRepository
from app.ui.dialogs.RecordPage import RecordPage

class Devices(RecordPage):
    def __init__(self):
        fields = [
            ("name", "Название", "text", ""),
            ("type", "Тип", ("SMARTPHONE", "CONTROLLER", "RECEIVER"), "CONTROLLER"),
            ("hardware_uid", "UID", "text", ""),
            ("model", "Модель", "text?", None),
            ("firmware_version", "Версия прошивки", "text?", None)
        ]

        columns = [("id", "ID")] + [(name, label) for name, label, kind, default in fields]
        super().__init__("Devices", DeviceRepository(), columns, fields)
        self.loadDevices = self.loadRecords
