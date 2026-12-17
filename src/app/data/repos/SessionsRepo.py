import time
from data.repos.TableRepo import TableRepository

class SessionRepository(TableRepository):
    def __init__(self):
        super().__init__("Session", createTime=("started_at",))

    def create(self, values):
        values = dict(values)
        values["ended_at"] = None if values["status"] == "ACTIVE" else int(time.time())

        return super().create(values)

    def update(self, record, values):
        values = dict(values)

        if values["status"] == "ACTIVE":
            values["ended_at"] = None
        else:
            values["ended_at"] = record["ended_at"] or int(time.time())

        super().update(record, values)
