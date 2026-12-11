from functools import lru_cache
from typing import TYPE_CHECKING
from app.core.config import settings, Settings
from app.db.session import get_db

if TYPE_CHECKING:
    from app.core.agent_builder import DeepAgentBuilder
    from app.services.agent_service import AgentService


@lru_cache
def get_agent_builder() -> "DeepAgentBuilder":
    from app.core.agent_builder import DeepAgentBuilder
    return DeepAgentBuilder()


@lru_cache
def get_agent_service() -> "AgentService":
    from app.services.agent_service import AgentService
    builder = get_agent_builder()
    return AgentService(builder)


def get_settings() -> Settings:
    return settings

