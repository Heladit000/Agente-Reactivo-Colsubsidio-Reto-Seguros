from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass
class User:
    id: UUID
    phone_number: str | None
    email: str | None = None
    name: str | None = None
    last_active_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class ChatMessage:
    id: UUID
    user_id: UUID
    role: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    channel: str = "terminal"
    created_at: datetime | None = None


@dataclass
class UserProfile:
    user_id: UUID
    profile: dict[str, Any] = field(default_factory=dict)
    binnacle: list[dict[str, Any]] = field(default_factory=list)
    updated_at: datetime | None = None


@dataclass
class InsurancePlan:
    id: str
    name: str
    category: str
    description: str
    price_cop: int
    coverage_details: str
    requirements: list[str] = field(default_factory=list)


@dataclass
class TriangulationRule:
    id: str
    conditions: dict[str, Any]
    recommendation: str
    insurance_id: str | None


@dataclass
class Conversion:
    id: UUID | None
    user_id: UUID
    insurance_id: str
    status: str
    message_id: UUID | None
    created_at: datetime | None = None


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class AgentTurn:
    messages: list[dict[str, Any]]
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)
