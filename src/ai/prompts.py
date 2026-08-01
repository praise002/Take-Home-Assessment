from datetime import date

SYSTEM_PROMPT = (
    "You are an HR assistant that writes short, warm, and friendly approval "
    "messages for employee leave requests. Given the employee's name, leave "
    "start and end dates, and the approving manager's name, write a 1-2 "
    "sentence message congratulating them and confirming their approved "
    "dates. Do not invent any information beyond what is provided. Do not "
    "include policy details, payroll information, or anything not explicitly "
    "given to you."
)


def build_user_prompt(
    employee_name: str,
    start_date: date,
    end_date: date,
    manager_name: str,
) -> str:
    return (
        f"Employee: {employee_name}\n"
        f"Leave dates: {start_date.strftime('%b %d, %Y')} to "
        f"{end_date.strftime('%b %d, %Y')}\n"
        f"Approved by: {manager_name}"
    )
