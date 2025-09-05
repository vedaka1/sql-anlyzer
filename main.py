from sql_analyzer.application.interactors.analyze_query import AnalyzeSqlQueryInteractor, Lang
from sql_analyzer.infrastructure.database.postgresql import database
from sql_analyzer.infrastructure.database.postgresql.gateway import PostgresqlGateway
from sql_analyzer.infrastructure.recommendations.generator import RecommendationsGenerator

query = """
select * from user;
"""

database.setup_engine('user:password@localhost:5432/db_name')
with database.session() as session:
    postgresql_gateway = PostgresqlGateway(session)
    recs_generator = RecommendationsGenerator()
    interactor = AnalyzeSqlQueryInteractor(postgresql_gateway, recs_generator)
    result = interactor.execute(query, lang=Lang.RU)
    if result.errors:
        for e in result.errors:
            print(e)
    print('PLAN:')
    print(result.plan)
    # print(json.dumps(result.plan, indent=4))
    print('\nSCORE:')
    print(result.score)
    print('\nRECOMMENDATIONS:')
    for idx, rec in enumerate(result.recommendations, start=1):
        print(f'{idx}. {rec}')
