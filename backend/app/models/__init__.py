"""Modelos ORM. La importación aquí expone el metadata completo para Alembic."""

from app.models.automation import AutomationRun
from app.models.base import TimestampsMixin, TimestampsOnlyMixin, UUIDPkMixin
from app.models.commercial import (
    Activity,
    AssignmentHistory,
    Company,
    Contact,
    DuplicateCandidate,
    Import,
    ImportRow,
    Lead,
    LeadItem,
    Reservation,
    Rubro,
    SuppressionList,
)
from app.models.communication import (
    Announcement,
    AnnouncementRead,
    ChatMessage,
    Conversation,
    FaqItem,
    Notification,
    OutboundMessage,
)
from app.models.documents import Document, Layout, Template, TemplateVersion
from app.models.identity import (
    AuditLog,
    Event,
    ExecutiveProfile,
    OrganizationSetting,
    RefreshToken,
    SenderAccount,
    User,
)
from app.models.inventory import Package, Stand, StandEvent, Zone

__all__ = [
    "Activity",
    "AssignmentHistory",
    "AuditLog",
    "AutomationRun",
    "Company",
    "Contact",
    "DuplicateCandidate",
    "Event",
    "ExecutiveProfile",
    "Import",
    "ImportRow",
    "Lead",
    "LeadItem",
    "Notification",
    "OrganizationSetting",
    "OutboundMessage",
    "Package",
    "RefreshToken",
    "Reservation",
    "Rubro",
    "SenderAccount",
    "Stand",
    "StandEvent",
    "SuppressionList",
    "TimestampsMixin",
    "TimestampsOnlyMixin",
    "UUIDPkMixin",
    "User",
    "Zone",
]
