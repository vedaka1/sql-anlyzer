from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from sql_analyzer.application.interfaces.gateways.postgresql import ExplainQueryResult, IPostgresqlGateway


class PostgresqlGateway(IPostgresqlGateway):
    __slots__ = ('_session',)

    def __init__(self, session: Session) -> None:
        self._session = session

    def explain_query(self, query: str) -> ExplainQueryResult:
        result = ExplainQueryResult()
        explain_query = text(f'EXPLAIN (COSTS, VERBOSE, BUFFERS, FORMAT JSON) {query}')
        try:
            cursor = self._session.execute(explain_query)
            result.plan = cursor.scalar_one_or_none()
        except SQLAlchemyError as e:
            result.errors = e.__dict__['orig']
        return result
