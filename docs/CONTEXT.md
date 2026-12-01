# MyOwnTMS — контекст для новой сессии

> Быстрый старт для работы с проектом. Нормативная спецификация:
> [`docs/SRS.md`](SRS.md). План реализации GitLab:
> [`docs/SESSION_BRIEF_GITLAB_ISSUES.md`](SESSION_BRIEF_GITLAB_ISSUES.md).
> План устранения замечаний security review:
> [`docs/SESSION_BRIEF_SECURITY_REMEDIATION.md`](SESSION_BRIEF_SECURITY_REMEDIATION.md).
> Brief сохраняет историческую LAN-only постановку; актуальная сетевая политика
> и фактический статус определены в этом файле и SRS.

## Что это за проект

MyOwnTMS — локальное desktop-приложение для независимого
тестировщика. Оно хранит тест-кейсы и баг-репорты, связи и вложения, позволяет
искать артефакты и экспортировать их в PDF, DOCX и Markdown.

Текущая версия приложения в коде — `1.0.0`. Разрабатываемая v1.1 добавляет
явную совместную работу над баг-репортами через один GitLab Self-Managed origin.
Нода может находиться в LAN или быть доступна через интернет, но подключение
должно идти по HTTPS к явно заданному доверенному origin. Тест-кейсы остаются
локальными.

## Стек

| Слой | Технология |
|---|---|
| Runtime | Python 3.10+ |
| GUI | PySide6 |
| Persistence | SQLAlchemy 2 + SQLite |
| Export | ReportLab, python-docx, Markdown |
| Package | PyInstaller, Windows EXE |
| GitLab client | httpx + REST API v4 |
| Tests | pytest, pytest-qt, httpx.MockTransport |

Прямой dependency intent хранится в `requirements.in` и
`requirements-dev.in`. Сгенерированные universal `requirements.txt` и
`requirements-dev.txt` фиксируют direct/transitive versions и SHA-256 для
Python 3.10+ на Linux/Windows; CI устанавливает dev graph через pip с
`--require-hashes --only-binary=:all:`.

## Архитектура

```text
src/
├── config.py              # data paths, enums, app version
├── main.py                # startup и QApplication
├── database/              # SQLAlchemy models/session
├── services/              # artifacts, attachments, links, ID generation
├── export/                # PDF, DOCX, Markdown
└── gui/                   # main window, dialogs, styles
```

Текущие сервисы сами выполняют `commit()`. Схема создаётся и обновляется через
небольшой embedded SQLite migration registry; Alembic не используется.
Runtime-данные лежат рядом с EXE в `data/`, а при запуске из source — в корневом
`data/`.

## Текущий статус

### Реализовано в source

- CRUD тест-кейсов и баг-репортов.
- ID `TC-ДДММГГ-ННН` / `BUG-ДДММГГ-ННН`.
- Статусы, приоритеты, серьёзность, даты и окружение.
- Связи между артефактами.
- Локальные вложения и относительные пути.
- Поиск, фильтры, сортировка и табличный GUI.
- PDF/DOCX/Markdown export.
- Windows PyInstaller spec.

Это source inspection, не runtime acceptance. Текущий test suite покрывает
миграции и GitLab HTTP boundary, но не весь legacy GUI/runtime baseline.

### Фактический remote-сценарий на 2026-11-30

По результату эксплуатации, сообщённому владельцем проекта, MyOwnTMS подключён
через интернет к удалённой GitLab-ноде. На неё успешно публикуются
баг-репорты/вложения и синхронизируются изменения, укладывающиеся в управляемую
схему Issue. После создания на remote labels с точными именами из схемы
MyOwnTMS успешно синхронизирует артефакты, перемещённые между колонками board,
через изменение managed status label.

Это подтверждает основной пользовательский happy path на фактической remote-
ноде, но не заменяет воспроизводимый acceptance report: GitLab edition/version,
роль пользователя, сертификат, команды/логи, timeout/retry, conflict flow,
Windows EXE и migration/rollback в текущей сессии отдельно не проверялись.

### TASK-DOC-001

- `docs/SRS.md` — создан.
- `docs/CONTEXT.md` — создан.
- `docs/SESSION_BRIEF_GITLAB_ISSUES.md` — создан.
- GitLab API adapter, project-profile/label-bootstrap, resumable publish,
  explicit sync и PySide6 GUI интеграции реализованы локально.

### TASK-SEC-001

- Локальная Git hygiene реализована до начала сетевой GitLab-интеграции.
- До очистки path-only inventory через `git ls-files` показал 14 файлов в
  `build/`, 18 в `dist/` (16 пользовательских вложений и одна runtime SQLite
  DB), 23 файла в `__pycache__/` и 4 raw `context/*.json`.
- `.gitignore` закрывает runtime `data/`, `dist/`, `build/`, Python bytecode,
  SQLite runtime/sidecars/backups и raw `context/*.json`.
- В исходной рабочей копии эти paths были удалены только из Git index, поэтому
  локальная `dist/data/tms.db` и все 16 файлов вложений там сохранились. В clean
  import runtime/user files не переносились.
- Единый `scripts/scan_secrets.py` проверяет tracked-path denylist, основные
  opaque/container signatures, non-ignored worktree и все reachable Git blobs;
  тот же redacted repository-security gate подключён в `.gitlab-ci.yml`.
- Clean import был подготовлен без старой `.git`. На 2026-11-30 локальный
  репозиторий находится на ветке `feature`, HEAD —
  `888846dd792996da66b535af66f2b4e70612d43e`, настроен GitHub `origin`; факт
  push текущего snapshot локально не проверялся. Предыдущая публикация может
  оставаться во внешних clones/caches.

### TASK-SEC-002

- Обычный Sync fail-closed перечитывает remote project до preview Issue GET,
  повторно до confirm Issue GET и непосредственно перед возможным PUT.
- Проверяются сохранённые ID/path/same-origin URL, Private visibility и
  `archived=False`; membership loss, metadata drift и network failure не
  подменяются состоянием `remote_missing` и не приводят к Issue mutation.
- Synthetic focused regressions — `57 passed`; broader non-GUI
  service/integration suite — `130 passed`. Runtime DB, реальные вложения,
  remote GitLab, GUI, CI и Windows EXE — **NOT RUN**.

### TASK-SEC-003

- Artifact-controlled values экранируются на единой literal-text границе
  до `ReportLab Paragraph`; exporter добавляет только доверенные
  `<br/>` для нормализованных переносов строк.
- Link/image/font-like payloads отображаются буквально и не вызывают
  resource reads; штатные attachment images остались отдельными `Image`
  flowables из explicit attachment path.
- Focused PDF tests — `4 passed`; full non-GUI suite — `140 passed`.
  Реальные runtime data/attachments и сеть не использовались;
  GUI, CI и Windows EXE — **NOT RUN**.

### TASK-SEC-004

- `requirements*.in` являются единственным редактируемым dependency intent;
  `requirements*.txt` — universal Python 3.10+ lock snapshots с exact
  direct/transitive versions, environment markers и SHA-256.
- Lock update воспроизводится pinned `uv==0.13.10`; обычная установка, CI и
  packaging используют standard pip с `--require-hashes`, а CI/Windows build
  также с `--only-binary=:all:`.
- Clean Linux Python 3.12.3 install из dev lock, `pip check` и full non-GUI
  suite — **PASS**, `140 passed`. Synthetic wrong-hash artifact отклонён pip;
  повторная генерация сохранила byte-identical lock SHA-256.
- GitLab CI и clean Windows install/build — **NOT RUN**.

### TASK-SEC-005

- `.gitignore` и tracked-path policy единого repository-security gate закрывают
  Vim/Nano/editor transient, backup/temp и OS metadata. Opaque
  archive/document и executable types проверяются по path и основным magic
  signatures, включая переименованный container.
- Redacted provider-format scan проверяет raw bytes text/binary worktree и всех
  locally reachable blobs; единый gate запускается обязательным job в GitLab
  CI и не выводит credential-like часть пути.
- Synthetic focused security-gate tests — `26 passed`; broader non-GUI suite —
  `166 passed`. Локальный repository-security scan — **PASS**, 0 findings.
- Read-only live remote check отдельно от cached refs подтвердил historical
  swap в опубликованной истории внешнего `feature`. Rewrite/force-push/cleanup
  не выполнялись и требуют отдельного решения владельца; реальный GitLab CI и
  Windows — **NOT RUN**.

### TASK-SEC-006

- PDF/DOCX exporters не меняют root logging policy при импорте и не
  журналируют absolute attachment paths, usernames, customer filenames,
  artifact content или raw exception text.
- Success/error diagnostics сохраняют номер вложения, этап и тип
  ошибки. PDF parser/file failure обрабатывается до success record;
  видимое в PDF/DOCX сообщение также не содержит customer path/filename.
- Focused source exporter tests — `9 passed`; full non-GUI suite — `171 passed`.
  Реальные data/attachments и сеть не использовались; packaged Windows behavior
  и CI — **NOT RUN**.

### TASK-SEC-007

- Artifact fields в viewer/editor GUI имеют единый plain-text contract:
  dynamic labels не auto-detect rich text, многострочные editors принимают и
  загружают только plain text.
- Markdown export использует только Markdown-экранирование без HTML entities и
  HTML tags; обычная пунктуация и настоящие переносы строк остаются читаемыми.
  Изображения
  копируются в sibling assets directory и подключаются relative references;
  absolute source paths и customer filenames в отчёт не попадают.
- Focused Markdown tests — `5 passed`; full non-GUI suite — `181 passed`.
  GUI regressions добавлены, но GUI runtime не стартовал без system
  `libEGL.so.1`; CI и Windows EXE также **NOT RUN**.

### TASK-SEC-008

- Сохранённый attachment path перед чтением, удалением или локальным открытием
  resolve-ится и обязан оставаться внутри текущего `data/attachments`; absolute
  legacy path внутри этого каталога поддерживается, absolute/traversal/symlink
  escape за его пределы отклоняется без файлового или DB-действия.
- `Открыть в GitLab` повторно проверяет непосредственно перед `openUrl` HTTPS,
  настроенный origin, точный project path и IID сохранённого Issue/Work Item.
- Focused path/publish/URL/sync tests — `75 passed`; full non-GUI suite —
  `180 passed`. GUI regression добавлен, но QtWidgets не загрузился без
  `libEGL.so.1`; remote GitLab, CI и Windows EXE — **NOT RUN**.

### TASK-GL-001

- Добавлен изолированный pytest-контур с временным data directory; тестовый
  override недоступен обычному runtime/EXE.
- `init_database()` использует embedded migration registry вместо
  `Base.metadata.create_all()`.
- Перед первой pending migration SQLite backup API создаёт согласованный backup;
  migrations и их registry-записи применяются в одной транзакции, затем
  выполняется `PRAGMA integrity_check`.
- Добавлены planned GitLab tables, поля источника/project у bug report и статус
  `Черновик`; legacy rows, links и attachments сохраняются.
- Focused tests: `6 passed`; runtime `data/`, `dist/data/` и пользовательские
  вложения не использовались.

### TASK-GL-002

- Добавлен `httpx>=0.27,<0.29` и изолированный REST API v4 adapter для current
  user/project checks, labels, Issue get/create/update и project upload.
- Origin ограничен HTTPS scheme/host/port без redirects, proxy environment и
  произвольных response URLs; HTTP доступен только pytest на loopback.
- TLS verification всегда включена через `SSLContext`; optional internal CA
  bundle должен быть существующим абсолютным файлом.
- PAT запрашивается callback только при первом сетевом действии, хранится в
  `SessionToken` текущего процесса, не попадает в repr/errors и очищается явно.
- Безопасные typed errors покрывают HTTP failures, timeout, TLS, connection и
  malformed JSON; `Retry-After` сохраняется как bounded metadata, auto-retry нет.
- `httpx.MockTransport`: `38 passed`; весь изолированный suite: `44 passed`.
  Подключение к remote GitLab по HTTPS подтверждено владельцем; точные
  certificate/version/error-path evidence — **NOT RECORDED**.

### TASK-GL-003

- Добавлен `GitLabProjectService`: remote project проверяется до локальной
  записи по numeric ID, `path_with_namespace`, same-origin web URL, private
  visibility и признаку archive.
- Локально поддерживаются несколько project profiles; PAT остаётся только в
  `SessionToken` и в SQLite-модель не попадает.
- Определены 13 Free/CE-compatible managed labels. Preview выполняет только
  чтение; подтверждение создаёт лишь показанные и всё ещё отсутствующие labels.
- После записи выполняется контрольное чтение; `labels_ready_at` фиксируется
  только при полном наборе labels. Pagination учитывается, rename обновляет
  профиль при preview, повторный bootstrap не создаёт дубли.
- Перед каждым publish проект и полный набор managed labels перечитываются. При
  label drift write блокируется, `labels_ready_at` сбрасывается и требуется новый
  preview/confirm bootstrap; Issue API не используется для неявного создания.
- Focused service/API tests: `14 passed`; весь изолированный suite: `58 passed`.
  Владелец подтвердил добавление labels и работу remote board happy path;
  точные role/TLS/version evidence — **NOT RECORDED**.

### TASK-GL-004

- Добавлены pure codec managed block/labels и `GitLabPublishService` с read-only
  preview, publish validation и сохранением `sync_uid`/`publishing` до POST.
- Неопределённый create восстанавливается project-scoped поиском точного marker;
  повторный запуск сначала ищет marker и не создаёт Issue вслепую.
- PNG/JPEG проверяются по расширению, сигнатуре и лимиту 10 MiB; upload bindings
  фиксируют attachment ID, SHA-256 и remote metadata после каждого файла.
- Partial upload сохраняет Issue и завершённые bindings; restart продолжает без
  повторной загрузки уже зафиксированных файлов.
- Если GitLab принял upload, но ответ потерян, незавершённый binding блокирует
  автоматический повтор POST, чтобы не создавать второй remote upload; такой
  исход требует операторской сверки.
- Финальное обновление сохраняет текст вне managed block и unmanaged labels.
- Focused client/codec/publish tests после label-drift regression: `55 passed`.
  Публикация артефактов на удалённую ноду через интернет подтверждена владельцем;
  lost-response/retry и точные TLS/version evidence на ней — **NOT RUN**.

### TASK-GL-005

- Добавлены pure normalized snapshots и field-level three-way merge для
  `base/local/remote`; preview различает pull, push, non-overlapping merge,
  conflict и no-op.
- `GitLabSyncService` повторно проверяет local/remote перед подтверждением,
  сохраняет внешний Markdown и unmanaged labels, а после каждого PUT выполняет
  контрольный GET.
- Отсутствующий `base_snapshot` восстанавливается из полностью проверенного
  связанного Issue; локальные отличия остаются в preview и не отправляются без
  подтверждения. Повреждённый snapshot остаётся fail-closed.
- Corrupt/missing/unknown managed block и несогласованные managed labels/state
  fail-closed с отдельными инструкциями по восстановлению схемы. Issue `404`
  повторно проверяет доступ к project: отсутствие членства показывается
  отдельно, а удалённый Issue получает `remote_missing`.
- Для `remote_missing` Sync предлагает подтверждённое локальное закрытие;
  re-publish создаёт новый Issue и marker только после нового preview и
  отдельного подтверждения.
- Close/Reopen синхронизируются через status label + Issue state; каждый
  same-field conflict требует явного выбора local/remote.
- Обычное service-level редактирование опубликованного бага переводит binding
  из `synced`/`remote_changed` в `local_changed`.
- Удаление опубликованного локального вложения сохраняет exact Markdown как
  pending removal до подтверждённого Sync. Attachment preview показывает
  `base/local/remote`; concurrent remote edit требует explicit choice.
- Hard-delete GitLab-bound bug заблокирован, пока Issue существует или его
  отсутствие не подтверждено. После отдельного Sync-подтверждения
  `remote_missing` и локального закрытия локальную копию можно удалить;
  возврат в `Черновик` остаётся заблокирован на service boundary.
- Неграфический suite после remote-missing delete regression 2026-11-30:
  `121 passed`. Явная remote-синхронизация схемных изменений и board-переходов
  через managed labels подтверждена владельцем; conflict/remote-missing flow на
  этой ноде — **NOT RUN**.

### TASK-GL-006

- Добавлены runtime-only настройки origin/internal CA/PAT, проверка соединения,
  управление validated project profiles и preview/confirm bootstrap labels.
- Список проектов фильтруется по текущему PAT через `membership=true`.
  Локальные баг-репорты не скрываются: до проверки membership маскируется имя
  GitLab-проекта и отключаются Sync/Open. Project `404` объясняется отсутствием
  членства/доступа, а `401` — неверным, недействительным или истёкшим PAT.
- Bug dialog поддерживает неполный `Черновик`, project/source/reference/sync
  state, локальное сохранение и preview/publish. Sync и безопасное открытие
  Issue находятся на main toolbar и доступны только на вкладке баг-репортов для
  одной выбранной опубликованной строки; массовый Sync отложен до v1.2.
- Main table показывает project/sync state; Edit доступен ровно для одного
  выбранного артефакта. Conflict dialog отображает base/local/remote, включая
  удаление вложения, и требует выбор для каждого конфликтующего поля. После
  первой публикации `Черновик` сразу недоступен.
- GitLab-операции выполняются через `QThreadPool` с отдельными DB sessions;
  progress/buttons исключают повторный запуск, а Qt auto-disconnect не доставляет
  результат уничтоженному widget.
- В GUI suite добавлены focused recovery/membership/delete regressions.
  Headless pytest-qt с одноразовым venv и распакованной только в `/tmp`
  `libEGL.so.1`: focused delete — `2 passed`; полный изолированный suite —
  `137 passed`. `compileall` и `git diff --check` — **PASS**.
  Основной remote GUI workflow подтверждён владельцем; manual responsiveness,
  систематический TLS/role smoke и Windows EXE — **NOT RUN**.

### TASK-GL-007

- `MyOwnTMS.spec` сохраняет явный allowlist public documentation/style assets;
  runtime data, SQLite DB, CA bundle, GitLab config и PAT в EXE не добавляются.
- PyInstaller `6.22.3` на Linux собрал one-file bundle; Analysis включил
  `httpx`, `httpcore`, `_ssl`, TLS libraries и `certifi/cacert.pem`.
- Неграфический изолированный suite: `102 passed`; hygiene и redacted secret scan
  — **PASS**.
- Frozen Linux startup и GUI suite остановились на отсутствующей системной
  `libEGL.so.1`; это не Windows acceptance.
- Отдельный отчёт и runbook: `docs/GITLAB_V1_1_ACCEPTANCE.md`.
- Исторический Linux bundle не пересобирался после последних незакоммиченных
  source-изменений labels/attachments/Draft guard.
- Remote publish/sync happy path частично подтверждён эксплуатацией. Clean
  Windows, migration/rollback, outage/PAT restart и сетевой capture — **NOT
  RUN**; задача остаётся открытой.

### План v1.1

| Task | Состояние |
|---|---|
| TASK-SEC-001 | Local hygiene PASS — commit и GitHub remote существуют; push status NOT VERIFIED |
| TASK-SEC-002 | Implemented locally; focused/broader non-GUI tests PASS; remote/GUI/CI/Windows NOT RUN |
| TASK-SEC-003 | Implemented locally; focused/broader non-GUI tests PASS; GUI/CI/Windows NOT RUN |
| TASK-GL-001 | Implemented locally — focused tests PASS; CI/real legacy DB NOT RUN |
| TASK-GL-002 | Implemented locally; MockTransport PASS; remote HTTPS USER-CONFIRMED |
| TASK-GL-003 | Implemented locally; tests PASS; remote labels/board happy path USER-CONFIRMED |
| TASK-GL-004 | Implemented locally; tests PASS; remote publish/upload USER-CONFIRMED |
| TASK-GL-005 | Implemented locally; tests PASS; schema/board sync USER-CONFIRMED |
| TASK-GL-006 | Headless GUI suite PASS; основной remote GUI flow USER-CONFIRMED |
| TASK-GL-007 | Packaging preflight PASS; remote acceptance PARTIAL; Windows acceptance NOT RUN |

## Ключевые решения v1.1

- Один GitLab Self-Managed instance, несколько Private projects.
- Нода может быть доступна по LAN или через интернет; HTTPS обязателен. Для
  публичного сертификата используется системное доверие, для внутреннего CA —
  явно выбранный CA bundle.
- Баг создаёт оператор в MyOwnTMS; заказчик не входит в GitLab.
- Синхронизируются только баг-репорты и PNG/JPEG.
- GitLab authoritative после публикации; SQLite остаётся offline cache.
- Нет background/startup sync: только явные Publish/Sync.
- Перед write/upload показывается preview.
- Личный PAT существует только в памяти текущего процесса.
- Черновик может быть неполным; публикация требует полных ISTQB-полей.
- Конфликт разрешается сравнением `base/local/remote` по каждому полю.
- Опубликованный баг нельзя hard-delete, пока Issue существует. Подтверждённо
  отсутствующий remote Issue (`remote_missing`) сначала закрывается локально
  через Sync, после чего локальную копию можно удалить с обычным подтверждением.
- Comments, assignees, milestones и test cases не входят в v1.1.

## Security boundary

Для доступной через интернет ноды основная граница — доверенный HTTPS origin,
Private projects, минимальные права пользователя/PAT, ограничение доступа к
ноде и её регулярное обновление. Для LAN-инсталляции дополнительно применимы
firewall/egress controls и внутренний CA. Приложение ограничивает API одним
origin, не следует redirects и не позволяет отключать TLS verification.

До `TASK-SEC-001` исходный Git index содержал `dist/data/tms.db`, пользовательские
изображения, build/dist outputs и raw `context/*.json`. Clean import создан из
очищенного snapshot без исходной `.git`, runtime/user files и старых commits;
denylist и `.gitignore` добавлены. Сейчас ветка `feature`, HEAD
`888846dd792996da66b535af66f2b4e70612d43e` и GitHub remote уже существуют;
содержимое remote и факт push текущего snapshot не проверялись. Предыдущая
публикация может сохраняться во внешних clones/caches; её удаление не входит в
clean import.

Никогда не выводить значения PAT, credentials или содержимое артефактов в логи и
отчёты проверок.

## Ключевые файлы

| Что | Где |
|---|---|
| Спецификация | `docs/SRS.md` |
| Implementation brief | `docs/SESSION_BRIEF_GITLAB_ISSUES.md` |
| Security remediation brief | `docs/SESSION_BRIEF_SECURITY_REMEDIATION.md` |
| Исторический Windows/LAN acceptance report | `docs/GITLAB_V1_1_ACCEPTANCE.md` |
| Обзор, установка и инструкция пользователя/GitLab | `README.md` |
| Модели | `src/database/models.py` |
| DB session/init | `src/database/session.py` |
| Artifact CRUD | `src/services/artifact_service.py` |
| Attachments | `src/services/attachment_service.py` |
| Bug dialog | `src/gui/widgets/bug_report_dialog.py` |
| Main window | `src/gui/main_window.py` |
| Data paths/enums | `src/config.py` |
| GitLab API adapter | `src/integrations/gitlab_client.py` |
| GitLab project profiles/labels | `src/services/gitlab_project_service.py` |
| GitLab managed block/labels | `src/services/gitlab_issue_codec.py` |
| GitLab resumable publish | `src/services/gitlab_publish_service.py` |
| GitLab explicit sync/merge | `src/services/gitlab_sync_service.py` |
| EXE config | `MyOwnTMS.spec` |

## Команды

```bash
# Запуск из source
python run.py

# Сборка существующего Windows EXE
pyinstaller MyOwnTMS.spec

# Текущая статическая проверка Python без запуска GUI
python3 -m compileall -q src tests run.py

# Изолированные тесты TASK-GL-001–007
python3 -m pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python3 -m pytest

# Проверка Markdown whitespace после изменения документации
git diff --check
```

В headless Linux для Qt может понадобиться системная `libEGL.so.1`. Не повышать
user-confirmed remote happy path до полного acceptance: manual responsiveness,
Windows EXE, реальная legacy-БД и перечисленные failure scenarios не проверены.

## Как продолжать работу

1. Прочитать этот файл, `docs/SRS.md` и brief целиком.
2. Проверить `git status --short`; не затрагивать пользовательские изменения.
3. Выполнять ровно одну numbered task из brief.
4. `TASK-SEC-001` hygiene уже выполнен локально; не выполнять commit/push/pull и
   не менять существующий remote без отдельного запроса владельца.
5. Для GitLab проверок разделять mock/local, user-confirmed remote, записанное
   live evidence и Windows/EXE acceptance. Незапущенное отмечать `NOT RUN`.
6. После каждой закрытой задачи синхронизировать статусы в SRS, CONTEXT и brief.

## Шаблон задачи для новой сессии

```text
Задача: [TASK-ID] — [краткое описание]
Контекст: прочитай docs/CONTEXT.md, docs/SRS.md и
docs/SESSION_BRIEF_GITLAB_ISSUES.md
Цель: выполнить только указанную numbered task
DoD: критерии указанной задачи из brief
Ограничения: не выполнять соседние задачи; не commit/push/pull; не изменять
remote GitLab без отдельного запроса; не использовать реальные runtime/user data
в тестах
```
