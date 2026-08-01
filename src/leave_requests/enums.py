import enum


class LeaveStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class MessageSource(str, enum.Enum):
    ai = "ai"
    template = "template"
