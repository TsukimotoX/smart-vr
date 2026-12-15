from data.repos.TableRepo import TableRepository
from data.repos.SessionsRepo import SessionRepository
from ui.pages.RecordPage import RecordPage, RecordTabs

class Sessions(RecordTabs):
    def __init__(self):
        fields = [
            ("setup_id", "ID конфигурации", "int", ""),
            ("status", "Статус", ("ACTIVE", "FINISHED", "ABORTED"), "ACTIVE")
        ]

        sessions = RecordPage("Сессии", SessionRepository(), [
            ("id", "ID"), ("setup_id", "Конфигурация"), ("started_at", "Начало (Unix)"),
            ("ended_at", "Конец (Unix)"), ("status", "Статус")
        ], fields)

        telemetry = RecordPage("Телеметрия", TableRepository("Telemetry"), [
            (field, field) for field in (
                "id", "session_id", "device_id", "timestamp_us", "sequence_no",
                "accel_x", "accel_y", "accel_z", "gyro_x", "gyro_y", "gyro_z",
                "quat_x", "quat_y", "quat_z", "quat_w", "position_x", "position_y",
                "position_z", "tracking_quality"
            )
        ])

        events = RecordPage("События", TableRepository("InputEvent"), [
            (field, field) for field in (
                "id", "session_id", "device_id", "timestamp_us", "control_code", "event_type", "value"
            )
        ])

        super().__init__("Sessions", [
            ("Сессии", sessions), ("Телеметрия", telemetry), ("События", events)
        ])
