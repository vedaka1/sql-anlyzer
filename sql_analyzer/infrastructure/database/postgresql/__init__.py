from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker


class PostgreSqlDatabase:
    def setup_engine(self, url: str) -> None:
        """
        Setup SQLAlchemy engine and sessionmaker

        Args:
            url: Database URL in format: `user:password@localhost:5432/db_name`
        """
        self._engine = create_engine(url=self._create_url(url))
        self.setup_sessionmaker(self._engine)

    def _create_url(self, url: str) -> str:
        return f'postgresql+psycopg://{url}'

    def setup_sessionmaker(self, engine: Engine) -> None:
        self._sessionmaker = sessionmaker(bind=engine)

    @contextmanager
    def session(self) -> Generator[Session]:
        with self._sessionmaker() as session:
            try:
                yield session
            except SQLAlchemyError as e:
                session.rollback()
                raise e
            finally:
                session.close()


database = PostgreSqlDatabase()
