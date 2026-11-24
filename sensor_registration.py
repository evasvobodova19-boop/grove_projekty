from datetime import datetime, timezone

import config
from unit_of_work import UnitOfWork


def register_sensors():
    """Register configured sensors after the database has been seeded."""
    with UnitOfWork() as uow:
        for code, sensor in config.SENSORS.items():
            uow.sensors.register(
                code,
                sensor["name"],
                sensor["type_code"],
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            )
        uow.commit()
