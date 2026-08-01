from datetime import date


def build_template_message(
    employee_name: str,
    start_date: date,
    end_date: date,
    manager_name: str,
) -> str:
    return (
        f"Hi {employee_name}, your leave request from {start_date} to "
        f"{end_date} has been approved by {manager_name}."
    )
