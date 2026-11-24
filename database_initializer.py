from database import create_schema
from database_seed import seed_database
from unit_of_work import UnitOfWork


def initialize_database():
    with UnitOfWork() as uow:
        create_schema(uow.connection)
        seed_database(uow.connection)
        uow.commit()
