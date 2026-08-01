import enum


class UserRole(str, enum.Enum):
    employee = "employee"
    manager = "manager"
