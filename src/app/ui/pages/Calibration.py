from data.repos.TableRepo import TableRepository
from ui.pages.RecordPage import RecordPage

class Calibration(RecordPage):
    def __init__(self):
        fields = [
            ("setup_id", "ID конфигурации", "int", ""),
            ("device_id", "ID устройства", "int", ""),
            ("gyro_bias_x", "Gyro X", "float", 0),
            ("gyro_bias_y", "Gyro Y", "float", 0),
            ("gyro_bias_z", "Gyro Z", "float", 0),
            ("accel_bias_x", "Accel X", "float", 0),
            ("accel_bias_y", "Accel Y", "float", 0),
            ("accel_bias_z", "Accel Z", "float", 0),
            ("orientation_offset_x", "Quaternion X", "float", 0),
            ("orientation_offset_y", "Quaternion Y", "float", 0),
            ("orientation_offset_z", "Quaternion Z", "float", 0),
            ("orientation_offset_w", "Quaternion W", "float", 1),
            ("position_offset_x", "Position X", "float?", None),
            ("position_offset_y", "Position Y", "float?", None),
            ("position_offset_z", "Position Z", "float?", None)
        ]

        columns = [("id", "ID")] + [(name, label) for name, label, kind, default in fields]
        super().__init__("Calibration", TableRepository("Calibration", createTime=("created_at",)), columns, fields)
