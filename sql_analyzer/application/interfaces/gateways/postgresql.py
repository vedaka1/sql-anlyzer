from abc import abstractmethod
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(slots=True, eq=False)
class ExplainQueryResult:
    plan: list[dict[str, Any]] | None = None
    errors: str | None = None


class IPostgresqlGateway(Protocol):
    @abstractmethod
    def explain_query(self, query: str) -> ExplainQueryResult: ...
