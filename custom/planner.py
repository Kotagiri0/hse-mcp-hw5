import datetime

from pydantic import BaseModel, Field


class Task(BaseModel):
    name: str = Field(min_length=1, description="Название задания")
    deadline: datetime.date = Field(description="Последний день работы, включительно")
    minutes: int = Field(gt=0, description="Оценка оставшегося времени в минутах")


class Day(BaseModel):
    date: datetime.date = Field(description="Дата, когда есть время на работу")
    minutes: int = Field(ge=0, le=1440, description="Свободные минуты в этот день")


def plan_deadlines(tasks: list[Task], availability: list[Day]) -> dict:
    """Разложить учебные задания по свободным дням до дедлайнов и показать нехватку времени.

    Задания можно делить между днями. Нужны название, дата дедлайна и минуты
    для каждого задания, а также даты и количество свободных минут.
    Если этих сведений не хватает, сначала уточните их у пользователя.
    """
    if len({task.name for task in tasks}) != len(tasks):
        raise ValueError("У заданий должны быть уникальные названия")
    if len({day.date for day in availability}) != len(availability):
        raise ValueError("Каждую дату нужно указать один раз")

    days = sorted(availability, key=lambda day: day.date)
    free = {day.date: day.minutes for day in days}
    blocks = {day.date: [] for day in days}
    unplanned = []

    for task in sorted(tasks, key=lambda task: task.deadline):
        remaining = task.minutes
        for day in days:
            if day.date > task.deadline or remaining == 0:
                break
            allocated = min(remaining, free[day.date])
            if allocated == 0:
                continue
            blocks[day.date].append({"task": task.name, "minutes": allocated})
            free[day.date] -= allocated
            remaining -= allocated

        if remaining:
            unplanned.append({
                "task": task.name,
                "deadline": task.deadline.isoformat(),
                "missing_minutes": remaining,
            })

    return {
        "feasible": not unplanned,
        "days": [
            {
                "date": day.date.isoformat(),
                "work": blocks[day.date],
                "free_minutes": free[day.date],
            }
            for day in days
        ],
        "unplanned": unplanned,
        "missing_minutes": sum(task["missing_minutes"] for task in unplanned),
    }
