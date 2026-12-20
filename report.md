# Отчёт по ДЗ 5

Выполнены пункты на **10**.

## 4. Готовый инструмент на localhost

Сначала запущен исходный сервер (до добавления поиска) с Python 3.14 и зависимостями из `requirements.txt`.

```bash
cd starter
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python server.py --host 127.0.0.1 --port 8000
```

В другом терминале выполнены четыре запроса.

```bash
curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":101,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"curl-hw5","version":"1.0"}}}'

curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  --data '{"jsonrpc":"2.0","method":"notifications/initialized"}'

curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  --data '{"jsonrpc":"2.0","id":102,"method":"tools/list"}'

curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  --data '{"jsonrpc":"2.0","id":103,"method":"tools/call","params":{"name":"ping","arguments":{}}}'
```

[Полный вывод с HTTP-заголовками и JSON-ответами всех четырёх команд](evidence/04-ping.txt).

- `initialize` вернул HTTP 200 и согласовал версию `2025-11-25`.
- `notifications/initialized` вернул HTTP 202 Accepted, `content-length: 0`. В уведомлении нет `id`.
- `tools/list` вернул `ping` с `inputSchema` `{"properties":{},"type":"object","title":"pingArguments"}`. Пустое множество свойств означает, что аргументы для вызова не нужны, поэтому передан объект `{}`.
- `tools/call` вернул HTTP 200 и следующий JSON.

```json
{"jsonrpc":"2.0","id":103,"result":{"content":[{"text":"pong","type":"text"}],"isError":false,"structuredContent":{"result":"pong"}}}
```

## 6. Поиск аудитории на localhost

В [tools.py](starter/tools.py) поиск перебирает расписание и сравнивает `club_id` без изменения регистра. В [server.py](starter/server.py) инструмент зарегистрирован рядом с `ping`.

```bash
cd starter
.venv/bin/python -m unittest discover -s tests -v
```

```text
test_all_clubs (test_lookup.LookupTests.test_all_clubs) ... ok
test_lookup_is_case_sensitive (test_lookup.LookupTests.test_lookup_is_case_sensitive) ... ok
test_unknown_club (test_lookup.LookupTests.test_unknown_club) ... ok
test_ping (test_ping.PingTests.test_ping) ... ok

Ran 4 tests in 0.000s
OK
```

[Вывод тестов](evidence/06-tests.txt). После перезапуска сервера `tools/list` вернул `ping` и `lookup_club_room`. В схеме поиска строковый `club_id` входит в список `required`.

После инициализации и получения списка выполнены два вызова (общие заголовки `Content-Type`, `Accept` и `MCP-Protocol-Version` те же).

```bash
curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  --data '{"jsonrpc":"2.0","id":103,"method":"tools/call","params":{"name":"lookup_club_room","arguments":{"club_id":"orbit"}}}'

curl -sS -i http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  --data '{"jsonrpc":"2.0","id":104,"method":"tools/call","params":{"name":"lookup_club_room","arguments":{"club_id":"ORBIT"}}}'
```

```json
{"jsonrpc":"2.0","id":103,"result":{"content":[{"text":"Б-204","type":"text"}],"isError":false,"structuredContent":{"result":"Б-204"}}}
{"jsonrpc":"2.0","id":104,"result":{"content":[{"text":"Клуб не найден","type":"text"}],"isError":false,"structuredContent":{"result":"Клуб не найден"}}}
```

[Полный обмен с сервером](evidence/06-lookup.txt), включая `tools/list`. Оба вызова вернули HTTP 200 и `isError: false`.

## 8. Контейнер на ВМ

Для запуска использована разрешённая в условии локальная машина. Docker Desktop работает в Linux-ВМ (ядро `7.0.14-linuxkit`, архитектура `aarch64`, контекст `desktop-linux`). Сервер упакован в [Dockerfile](starter/Dockerfile). Сначала остановлен Python-процесс из предыдущего пункта.

```bash
cd starter
docker build -t hw5-club-mcp:1.0 .
docker run -d --name hw5-club-mcp -p 127.0.0.1:8000:8000 hw5-club-mcp:1.0
docker ps --filter name=hw5-club-mcp
```

Сервер внутри контейнера слушает `0.0.0.0:8000`, а опубликованный порт доступен через `127.0.0.1:8000` на ноутбуке. SSH-туннель здесь не понадобился, поскольку клиент и Docker Desktop работают на одной машине.

```text
CONTAINER ID   IMAGE              COMMAND                  CREATED         STATUS         PORTS                      NAMES
b49a1891047a   hw5-club-mcp:1.0   "python server.py --…"   3 seconds ago   Up 2 seconds   127.0.0.1:8000->8000/tcp   hw5-club-mcp
```

В этом же сеансе повторены `initialize`, `notifications/initialized`, `tools/list` и два `tools/call`. В списке есть `ping` и `lookup_club_room`, запрос с `orbit` вернул `Б-204`, с `ORBIT` — `Клуб не найден`. Оба результата без ошибки инструмента.

- [Журнал сборки образа](evidence/08-build.txt)
- [Единый сеанс Docker и curl, включая `docker ps`, версию ядра, список инструментов и результаты](evidence/08-container.txt)

## 10. Вопрос ассистенту

Клиент — Codex CLI 0.177.3. Подключение по Streamable HTTP к контейнеру по адресу `http://127.0.0.1:8000/mcp`. Для диалога отдельный пустой рабочий каталог. Включён инструмент `lookup_club_room`, отключены shell и веб-поиск. Для этого инструмента разрешён автоматический вызов.

Команда запуска клиента из пустого каталога:

```bash
codex exec --ignore-user-config --ephemeral --skip-git-repo-check -s read-only \
  --disable shell_tool --json \
  -c 'mcp_servers.clubs.url="http://127.0.0.1:8000/mcp"' \
  -c 'mcp_servers.clubs.enabled_tools=["lookup_club_room"]' \
  -c 'mcp_servers.clubs.default_tools_approval_mode="approve"' \
  -c 'mcp_servers.clubs.required=true' \
  -c 'web_search="disabled"' \
  'Где встречается клуб с идентификатором orbit?'
```

**Вопрос:** Где встречается клуб с идентификатором orbit?

**Вызов инструмента:** `clubs.lookup_club_room`

Аргументы:

```json
{"club_id":"orbit"}
```

Результат:

```json
{"content":[{"type":"text","text":"Б-204"}],"structured_content":{"result":"Б-204"}}
```

**Ответ ассистента:** Клуб `orbit` встречается в аудитории **Б-204**.

[Исходная JSONL-запись диалога](evidence/10-dialog.jsonl) содержит события начала и завершения вызова, аргументы, фактический результат и финальный ответ. Начальная попытка настройки клиента столкнулась с запросом интерактивного подтверждения инструмента, после явного разрешения локального инструмента выполнен показанный диалог.

## Дополнительно

[Конкурсный сервер — MCP Doctor](custom/DOCTOR.md). Он проверяет основной и резервные MCP-серверы, сравнивает схемы инструментов и выполняет настроенные контрольные примеры. В реальной демонстрации зеркало успешно прошло проверку, на NanoPi выявлено изменение схемы, один сервер был недоступен, а у локальной копии с совпадающей схемой контрольный вызов обнаружил устаревшие данные. [Диалог с ассистентом](evidence/doctor-canary-dialog.jsonl), [результаты проверки](evidence/doctor-direct-canaries.json).

[Дополнительный сервер — планировщик учебных дедлайнов](custom/README.md). Он рассчитывает распределение времени по дням и показывает дефицит времени для заданий. [Результаты тестов](evidence/custom-tests.txt) и [реальный вызов из ассистента](evidence/custom-dialog.jsonl).

[Эксперимент с десятью запросами](assignment/RESULTS.md) — в первом прогоне 9/10 по каждому критерию, в новом прогоне после изменения описания инструмента и уточнения запроса ID 10 — **10/10 по всем трём критериям**. Сохранены [первый прогон](assignment/eval-baseline.csv), [итоговая таблица](assignment/eval.csv) и все записи обоих прогонов. [Проверка обновлённого сервера в Docker](evidence/improved-container.txt) подтверждает сохранение исходного поведения.
