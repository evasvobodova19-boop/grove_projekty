from contextlib import suppress

from database import open_connection
from measurement_repository import MeasurementRepository
from sensor_repository import SensorRepository


class UnitOfWork:
    """Manage one SQLite transaction for a single use case."""

    def __init__(self):
        self._connection = None
        self._used = False
        self._sensors = None
        self._measurements = None

    @property
    def connection(self):
        if self._connection is None:
            raise RuntimeError("UnitOfWork has no active connection")
        return self._connection

    @property
    def sensors(self) -> SensorRepository:
        connection = self.connection
        if self._sensors is None:
            self._sensors = SensorRepository(connection)
        return self._sensors

    @property
    def measurements(self) -> MeasurementRepository:
        connection = self.connection
        if self._measurements is None:
            self._measurements = MeasurementRepository(connection)
        return self._measurements

    def __enter__(self):
        if self._used:
            raise RuntimeError("UnitOfWork can only be entered once")

        connection = open_connection()
        try:
            connection.execute("BEGIN")
        except BaseException:
            connection.close()
            raise

        self._connection = connection
        self._used = True
        return self

    def commit(self):
        connection = self.connection
        try:
            connection.commit()
        except BaseException:
            # Cleanup failures must not replace the commit failure.
            with suppress(BaseException):
                connection.rollback()
            with suppress(BaseException):
                self._close_connection()
            raise
        self._close_connection()

    def __exit__(self, exc_type, exc_value, traceback):
        if self._connection is not None:
            try:
                self._connection.rollback()
            finally:
                self._close_connection()

    def _close_connection(self):
        connection = self._connection
        self._connection = None
        self._sensors = None
        self._measurements = None
        connection.close()
