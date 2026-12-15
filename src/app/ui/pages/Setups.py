from data.repos.TableRepo import TableRepository
from ui.pages.RecordPage import RecordPage, RecordTabs

class Setups(RecordTabs):
    def __init__(self):
        setupFields = [
            ("name", "Название", "text", ""),
            ("description", "Описание", "text?", None)
        ]
        deviceFields = [
            ("setup_id", "ID конфигурации", "int", ""),
            ("device_id", "ID устройства", "int", ""),
            ("role", "Роль", ("HMD", "LEFT_CONTROLLER", "RIGHT_CONTROLLER", "TRACKER", "RECEIVER"), "HMD"),
            ("enabled", "Активно (0/1)", "int", 1)
        ]
        pairingFields = [
            ("controller_id", "ID контроллера", "int", ""),
            ("receiver_id", "ID приёмника", "int", ""),
            ("protocol", "Протокол", ("ESP_NOW", "NRF24", "CUSTOM_2_4_GHZ"), "ESP_NOW"),
            ("radio_address", "Радиоадрес", "text?", None),
            ("channel", "Канал", "int?", 1)
        ]

        setups = RecordPage("Конфигурации", TableRepository(
            "VRSetup", createTime=("created_at", "updated_at"), updateTime=("updated_at",)
        ), [("id", "ID"), ("name", "Название"), ("description", "Описание")], setupFields)

        devices = RecordPage("Устройства конфигурации", TableRepository(
            "SetupDevice", keys=("setup_id", "device_id")
        ), [(name, label) for name, label, kind, default in deviceFields], deviceFields)

        pairings = RecordPage("Радиосопряжения (записи БД)", TableRepository(
            "RadioPairing", createTime=("paired_at",)
        ), [("id", "ID")] + [(name, label) for name, label, kind, default in pairingFields], pairingFields)

        super().__init__("Setups", [
            ("Конфигурации", setups), ("Состав", devices), ("Сопряжения", pairings)
        ])
