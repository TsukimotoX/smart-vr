from data.repos.TableRepo import TableRepository

class DeviceRepository(TableRepository):
    def __init__(self):
        super().__init__("Device", createTime=("created_at",))
