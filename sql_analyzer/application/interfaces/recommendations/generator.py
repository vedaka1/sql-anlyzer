from abc import abstractmethod
from typing import Any, Protocol

from sql_analyzer.application.common.enums import Lang


class IRecommendationsGenerator(Protocol):
    @abstractmethod
    def generate(self, plan: dict, *, lang: Lang) -> dict[str, Any]: ...
