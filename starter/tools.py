import json
from pathlib import Path

SCHEDULE = json.loads(Path(__file__).with_name("schedule.json").read_text(encoding="utf-8"))


def ping() -> str:
    """Проверить связь с сервером"""
    return "pong"


def lookup_club_room(club_id: str) -> str:
    """Найти аудиторию клуба по точному идентификатору.

    Идентификатор чувствителен к регистру; передайте его без изменений.
    Если клуб не найден, сообщите результат без повторного вызова с другим
    регистром. Сохраняйте обозначение аудитории, включая кириллические буквы.
    Если идентификатор не указан, уточните его у пользователя.
    """
    for club in SCHEDULE:
        if club["club_id"] == club_id:
            return club["room"]
    return "Клуб не найден"
