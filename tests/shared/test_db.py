import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from paylink.shared.db import sqlalchemy_url, unit_of_work


def test_plain_postgres_url_uses_the_psycopg3_driver():
    assert sqlalchemy_url("postgresql://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert sqlalchemy_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert sqlalchemy_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert sqlalchemy_url("sqlite://") == "sqlite://"


@pytest.fixture
def factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'uow.db'}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE t (x INTEGER)"))
    yield sessionmaker(bind=engine)
    engine.dispose()


def count(factory) -> int:
    with factory() as session:
        return session.execute(text("SELECT COUNT(*) FROM t")).scalar_one()


def test_unit_of_work_commits_on_success(factory):
    with unit_of_work(factory) as session:
        session.execute(text("INSERT INTO t VALUES (1)"))

    assert count(factory) == 1


def test_unit_of_work_rolls_back_on_error(factory):
    with pytest.raises(RuntimeError):
        with unit_of_work(factory) as session:
            session.execute(text("INSERT INTO t VALUES (1)"))
            raise RuntimeError("audit write failed")

    assert count(factory) == 0
