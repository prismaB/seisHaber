"""Database access shared by the operator commands."""

from contextlib import contextmanager


@contextmanager
def open_repository(*, exclusive: bool = False):
    from sqlalchemy import text
    from sqlalchemy.exc import SQLAlchemyError

    from seis_haber.storage.database import make_engine
    from seis_haber.storage.repository import RawRecordRepository

    engine = None
    try:
        engine = make_engine(connect_args={"connect_timeout": 5, "read_timeout": 30, "write_timeout": 30})
        with engine.connect() as connection:
            def check_lock():
                statement = text(
                    "SELECT IS_USED_LOCK(SHA2(CONCAT('seishaber:', DATABASE()), 256)) = CONNECTION_ID()"
                )
                if connection.scalar(statement) != 1:
                    raise RuntimeError("The MySQL operation lock was lost.")

            if exclusive:
                statement = text("SELECT GET_LOCK(SHA2(CONCAT('seishaber:', DATABASE()), 256), 0)")
                if connection.scalar(statement) != 1:
                    raise RuntimeError("Another seisHaber process is writing to this database.")
            else:
                connection.execute(text("SELECT 1"))
            try:
                repository = RawRecordRepository(engine)
                yield (repository, check_lock) if exclusive else repository
            finally:
                if exclusive:
                    connection.invalidate()  # Closing the MySQL session releases its lock.
    except SQLAlchemyError as exc:
        raise RuntimeError(
            f"{type(exc).__name__}. Check MySQL connectivity, permissions and migrations."
        ) from exc
    finally:
        if engine is not None:
            engine.dispose()
