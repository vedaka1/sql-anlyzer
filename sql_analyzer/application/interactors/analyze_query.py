from dataclasses import dataclass
from typing import Any, cast

from sql_analyzer.application.common.enums import Lang
from sql_analyzer.application.interfaces.gateways.postgresql import IPostgresqlGateway
from sql_analyzer.application.interfaces.recommendations.generator import IRecommendationsGenerator


@dataclass(slots=True, eq=False)
class AnalyzeSqlQueryResult:
    plan: list[dict[str, Any]]
    recommendations: list[str]
    score: int
    errors: list[str]


class AnalyzeSqlQueryInteractor:
    __slots__ = ('_database_gateway', '_recs_generator')

    def __init__(self, database_gateway: IPostgresqlGateway, recs_generator: IRecommendationsGenerator) -> None:
        self._database_gateway = database_gateway
        self._recs_generator = recs_generator

    def execute(self, query: str, *, lang: Lang = Lang.EN) -> AnalyzeSqlQueryResult:
        explain_result = self._database_gateway.explain_query(query)
        if errors := explain_result.errors:
            return AnalyzeSqlQueryResult([{}], [], 0, [errors])
        if not explain_result.plan:
            raise ValueError('Plan not found')
        # plan comes as a list with one dict in PostgreSQL JSON format
        plan_any: Any = explain_result.plan
        plan_dict = cast(dict[str, Any], plan_any[0] if isinstance(plan_any, list) and plan_any else plan_any)
        recommendations_result = self._recs_generator.generate(plan_dict, lang=lang)

        return AnalyzeSqlQueryResult(
            explain_result.plan,
            recommendations_result['recommendations'],
            recommendations_result['score'],
            [],
        )
