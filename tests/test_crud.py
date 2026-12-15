import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "app"))

from data.database import Database
from data.repos.DevicesRepo import DeviceRepository
from data.repos.TableRepo import TableRepository
from data.repos.SessionsRepo import SessionRepository

class CrudTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.originalPath = Database.dbPath
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(setattr, Database, "dbPath", self.originalPath)
        Database.dbPath = str(Path(self.temp.name) / "SmartVR.db")
        shutil.copyfile(self.originalPath, Database.dbPath)

    def testCrud(self):
        devices = DeviceRepository()
        setups = TableRepository("VRSetup", createTime=("created_at", "updated_at"), updateTime=("updated_at",))
        links = TableRepository("SetupDevice", keys=("setup_id", "device_id"))
        sessions = SessionRepository()
        uid = "TEST-" + uuid4().hex

        deviceId = devices.create({"hardware_uid": uid, "name": "Controller", "type": "CONTROLLER"})
        device = next(row for row in devices.getAll() if row["id"] == deviceId)
        devices.update(device, {"name": "Controller edited"})
        self.assertEqual(next(row for row in devices.getAll() if row["id"] == deviceId)["name"], "Controller edited")

        with self.assertRaises(sqlite3.IntegrityError):
            devices.create({"hardware_uid": uid, "name": "Duplicate", "type": "CONTROLLER"})

        setupId = setups.create({"name": "Test setup"})
        setup = next(row for row in setups.getAll() if row["id"] == setupId)
        links.create({"setup_id": setupId, "device_id": deviceId, "role": "LEFT_CONTROLLER", "enabled": 1})
        link = next(row for row in links.getAll() if row["setup_id"] == setupId)
        links.update(link, {"enabled": 0})
        self.assertEqual(next(row for row in links.getAll() if row["setup_id"] == setupId)["enabled"], 0)

        sessionId = sessions.create({"setup_id": setupId, "status": "ACTIVE"})
        session = next(row for row in sessions.getAll() if row["id"] == sessionId)
        self.assertIsNone(session["ended_at"])
        sessions.update(session, {"status": "FINISHED"})
        self.assertIsNotNone(next(row for row in sessions.getAll() if row["id"] == sessionId)["ended_at"])

        setups.delete(setup)
        self.assertFalse(any(row["setup_id"] == setupId for row in links.getAll()))
        self.assertFalse(any(row["id"] == sessionId for row in sessions.getAll()))
        devices.delete(device)
        self.assertFalse(any(row["id"] == deviceId for row in devices.getAll()))

if __name__ == "__main__":
    unittest.main()
