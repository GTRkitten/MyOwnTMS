# SRS: MyOwnTMS v1.1 — локальная TMS с GitLab Issues

**Статус документа:** baseline v1.0 подтверждён чтением исходного кода;
test foundation, SQLite migrations, GitLab API boundary, project bootstrap,
resumable publish, explicit sync и PySide6 UX из `TASK-GL-001`–006 реализованы
локально; remote publish/upload и синхронизация schema-compatible изменений,
включая board-переходы через managed labels, подтверждены владельцем. Local
packaging preflight из `TASK-GL-007` выполнен; воспроизводимый remote/Windows
acceptance остаётся частичным.

**Дата актуализации:** 2026-11-30

## Goal

Сохранить MyOwnTMS локальным desktop-приложением, которое полноценно работает
без сети и хранит тестовые артефакты на компьютере пользователя, но добавить
контролируемую совместную работу над баг-репортами через GitLab Self-Managed.

Главный сценарий v1.1: оператор быстро фиксирует сообщение заказчика локально,
дополняет его до структурированного баг-репорта и явно публикует в приватный
GitLab Issue. GitLab-нода может находиться в LAN или быть доступна через
интернет; разрешена передача только на явно настроенный доверенный HTTPS origin
после preview и подтверждения пользователя.

## Users and Stakeholders

- **Оператор / тестировщик:** создаёт и редактирует локальные артефакты,
  публикует баги и разрешает конфликты синхронизации.
- **Внутренняя команда:** работает с опубликованными Issue через GitLab.
- **Заказчик:** сообщает о проблеме оператору, но не получает доступ к GitLab в
  рамках v1.1.
- **Администратор GitLab:** обеспечивает приватные проекты, HTTPS, учётные
  записи/роли, сертификат и защиту доступной по сети ноды.

## Success Criteria

1. Без GitLab и без сети сохраняются все существующие локальные функции.
2. Неполное сообщение заказчика можно сохранить как локальный черновик.
3. Перед публикацией пользователь видит проект, передаваемые поля и файлы.
4. Один локальный баг создаёт не более одного GitLab Issue даже после сбоя или
   неопределённого результата запроса.
5. Основные поля, статусы, приоритет, серьёзность и изображения синхронизируются
   только по явной команде.
6. Параллельные изменения одного поля не перезаписываются молча.
7. Личный GitLab-токен не сохраняется на диск и не попадает в логи.
8. Приложение не обращается ни к каким внешним адресам, кроме заранее
   настроенного доверенного GitLab origin.
9. Существующие SQLite-данные и вложения сохраняются при обновлении.

## Scope / Out-of-Scope

### Existing baseline v1.0 — implemented in source

- Локальные тест-кейсы и баг-репорты.
- ID формата `TC-ДДММГГ-ННН` и `BUG-ДДММГГ-ННН`.
- Статусы, приоритеты, серьёзность, окружение и даты изменения.
- Связи между тест-кейсами и багами.
- Локальные вложения.
- Поиск, фильтры и сортировка.
- Экспорт PDF, DOCX и Markdown.
- PySide6 GUI, SQLAlchemy и SQLite.
- Упаковка Windows EXE через PyInstaller.

Этот перечень подтверждён чтением исходного кода. Добавленный test suite
проверяет migrations и GitLab HTTP boundary, но полный runtime/GUI/EXE baseline
ещё не покрыт и acceptance не считается выполненным.

### In-Scope v1.1

- Быстрый локальный черновик баг-репорта.
- Необязательные метаданные источника сообщения.
- Один GitLab Self-Managed instance в LAN или на удалённой ноде через интернет
  и несколько приватных проектов.
- Личный PAT каждого оператора, существующий только в памяти процесса.
- Явная настройка и проверка проектов.
- Явная подготовка labels после preview и подтверждения.
- Создание и обновление GitLab Issue через REST API v4.
- Загрузка PNG/JPEG во вложения GitLab Issue.
- Локальный кеш опубликованных Issue.
- Трёхсторонняя синхронизация и разрешение конфликтов по полям.
- Закрытие и переоткрытие Issue.
- Безопасная миграция существующей SQLite-базы.
- Сборка и ручная проверка Windows EXE.
- Прекращение отслеживания runtime-БД, пользовательских вложений, build/dist и
  сырых context histories до подключения репозитория к GitLab.

### Out-of-Scope v1.1

- GitLab.com и другие SaaS-хранилища; поддерживается только явно настроенная
  GitLab Self-Managed нода.
- Автоматизированное развёртывание и администрирование GitLab Self-Managed из
  MyOwnTMS.
- Фоновая или периодическая синхронизация.
- Массовая синхронизация нескольких выбранных баг-репортов; она отложена до
  v1.2 и не должна неявно запускаться при множественном выборе в v1.1.
- Webhooks и входящие соединения к MyOwnTMS.
- Импорт Issue, изначально созданных в GitLab.
- Синхронизация тест-кейсов и связей между артефактами.
- GitLab comments, assignees, milestones, boards и Service Desk внутри GUI.
- Доступ заказчика к GitLab.
- Хранение персональных данных заказчика, кроме переданного им содержания бага.
- Переписывание уже опубликованной Git-истории.
- Автоматическое удаление удалённых Issue или GitLab uploads.

## Functional Requirements

### FR-1: Локальные артефакты

1. Существующие test case и bug report операции сохраняют обратную
   совместимость.
2. Тест-кейсы всегда остаются локальными.
3. Баг до первой публикации является исключительно локальным артефактом.
4. Отсутствие GitLab, токена или сети не блокирует локальное создание,
   редактирование, поиск и экспорт.
5. Названия, описания, шаги, результаты, условия и окружение имеют единый
   контракт plain text независимо от локального или GitLab source.
6. Viewer/editor widgets отображают и загружают эти поля буквально, без
   auto-detect HTML/Qt rich text; edit/view cycle не изменяет содержимое.
7. Markdown exporter литерализует все artifact-controlled values. PNG/JPEG
   копируются рядом с отчётом под exporter-generated именами и подключаются
   только relative references; absolute source path и customer filename в
   документ не попадают.

### FR-2: Быстрая фиксация сообщения заказчика

1. Статус баг-репорта расширяется значением `Черновик`.
2. Для сохранения черновика достаточно заголовка или описания исходного
   сообщения.
3. Добавляются необязательные поля:
   - `source_channel`: `email`, `messenger`, `phone`, `meeting`, `other`;
   - `external_reference`: внешний номер или ссылка без учётных данных.
4. Проект можно выбрать при создании или перед публикацией.
5. Для публикации обязательны проект, заголовок, шаги воспроизведения,
   ожидаемый и фактический результаты.

### FR-3: GitLab instance и токен

1. v1.1 поддерживает один GitLab Self-Managed origin, доступный по LAN или через
   интернет.
2. URL должен использовать HTTPS; HTTP допускается только для автоматизированных
   тестов на loopback.
3. Можно указать путь к внутреннему CA bundle.
4. Отключение проверки TLS через GUI или конфигурацию запрещено.
5. PAT вводится при первом сетевом действии в текущем сеансе.
6. PAT хранится только в памяти, очищается при завершении процесса и никогда не
   записывается в SQLite, QSettings, файлы, логи или crash reports.
7. Для обычного PAT текущему REST-сценарию требуется scope `api` и минимально
   необходимая роль в выбранных проектах для чтения проекта, создания/изменения
   Issues, labels и Markdown uploads. Если установленная версия GitLab
   поддерживает совместимый fine-grained token, предпочтительны только эти
   операции.

### FR-4: Проекты и labels

1. Один MyOwnTMS обслуживает несколько GitLab-проектов одного instance.
2. Локальный профиль проекта хранит имя заказчика/проекта, numeric GitLab ID,
   `path_with_namespace`, web URL и активность.
3. Добавление профиля требует успешной проверки доступа текущим токеном.
4. Проект должен быть приватным; иной visibility блокирует настройку.
5. Список GitLab-проектов показывает только локальные профили, возвращённые
   GitLab для текущего PAT с `membership=true`. Локальные баг-репорты всегда
   остаются видимыми offline; до проверки membership имя их GitLab-проекта
   скрыто, а сетевые Sync/Open недоступны.
6. Подготовка проекта сначала показывает недостающие labels и только после
   подтверждения создаёт их.
7. Используются Free/CE-совместимые обычные labels:
   - `myowntms`;
   - `myowntms-status-{new|in-progress|verified|closed}`;
   - `myowntms-priority-{critical|high|medium|low}`;
   - `myowntms-severity-{critical|major|minor|trivial}`.
8. Приложение обеспечивает ровно один label каждой управляемой группы и
   сохраняет все неуправляемые labels.
9. Непосредственно перед publish приложение повторно читает проект и полный
   набор managed labels. Если хотя бы один label исчез, Issue write блокируется,
   локальный `labels_ready_at` сбрасывается, а оператор должен снова выполнить
   preview и подтверждённый bootstrap. Publish не создаёт labels неявно.

### FR-5: Preview и публикация

1. До первого POST пользователь видит destination project, заголовок, все
   передаваемые поля и список файлов.
2. Пользователь явно подтверждает публикацию.
3. Заголовок Issue имеет формат `[BUG-ID] Заголовок`.
4. Description содержит версионированный managed block:

```markdown
<!-- MYOWNTMS:BEGIN version=1 sync_uid=<uuid> -->
## Описание
## Шаги воспроизведения
## Ожидаемый результат
## Фактический результат
## Окружение
## Источник
## Вложения
<!-- MYOWNTMS:END -->
```

5. `sync_uid` генерируется и сохраняется до сетевого запроса.
6. После создания Issue локально сохраняются global Issue ID, project IID,
   web URL и remote `updated_at`.
7. При неопределённом результате create-запроса приложение ищет точный
   `sync_uid` в выбранном проекте. Повторный create без такой проверки запрещён.
8. Частично завершённая публикация помечается как resumable error; созданный
   Issue автоматически не удаляется.

### FR-6: Вложения

1. В v1.1 передаются только PNG и JPEG.
2. Перед upload проверяются расширение, фактический формат, размер и наличие
   файла; абсолютный локальный путь не передаётся.
3. Локальный лимит по умолчанию — 10 MiB на файл.
4. После upload сохраняются remote upload ID/URL, Markdown, SHA-256 локального
   содержимого и время загрузки.
5. Повторная синхронизация не загружает файл с тем же attachment ID и SHA-256.
   Если результат upload неопределён и response metadata не получены,
   автоматический повтор POST блокируется во избежание remote-дубликата.
6. GitLab Markdown размещается только в секции `Вложения` managed block.
7. Удаление локального вложения убирает ссылку из managed block, но не удаляет
   GitLab upload автоматически. До удаления upload binding точный Markdown
   фиксируется как pending removal; Sync показывает его в `base/local/remote`
   preview, требует explicit resolution при concurrent remote edit и очищает
   intent только после подтверждённого результата.
8. Файлы, добавленные вручную в GitLab, автоматически локально не скачиваются.

### FR-7: Явная синхронизация

1. Приложение не выполняет сетевых запросов при старте, открытии или обычном
   локальном сохранении.
2. `Синхронизировать` сначала получает текущий Issue, затем сравнивает
   нормализованные `base`, `local` и `remote` snapshots.
3. Remote-only изменения обновляют локальный кеш.
4. Local-only изменения показываются в preview и отправляются после
   подтверждения.
5. Изменения разных полей объединяются автоматически, но итоговая отправка
   требует preview.
6. Разные изменения одного поля требуют явного выбора local/remote.
7. Поля сравнения: title, description, reproduction steps, expected result,
   actual result, environment, source metadata, status, priority и severity.
8. Текст GitLab description вне managed block сохраняется без изменений.
9. Отсутствующий или повреждённый managed block запрещает автоматическую запись.
10. Если binding и корректный remote Issue существуют, но локальный
    `base_snapshot` отсутствует, Sync восстанавливает baseline из проверенного
    remote Issue. Локальные отличия после этого показываются как изменения для
    отправки и требуют обычного preview/подтверждения. Повреждённый snapshot
    автоматически не восстанавливается.
11. В v1.1 команда синхронизации применяется ровно к одному выбранному
    опубликованному баг-репорту. Массовая синхронизация планируется для v1.2.

### FR-8: Статусы и жизненный цикл

| MyOwnTMS | GitLab state | Managed label |
|---|---|---|
| Черновик | Issue отсутствует | отсутствует |
| Новый | opened | `myowntms-status-new` |
| В работе | opened | `myowntms-status-in-progress` |
| Проверен | opened | `myowntms-status-verified` |
| Закрыт | closed | `myowntms-status-closed` |

1. Remote closed state переводит локальный баг в `Закрыт`.
2. Несогласованные remote state и status label считаются конфликтом.
3. Опубликованный баг нельзя hard-delete из главного окна, пока связанный Issue
   существует или его отсутствие не подтверждено.
4. `404` Issue повторно проверяется чтением project: отсутствие доступа к
   project показывается как ошибка членства, а подтверждённо удалённый Issue
   получает состояние `remote_missing`.
5. Для `remote_missing` Sync может после отдельного подтверждения закрыть баг
   локально. Только после этого локальную копию можно hard-delete через обычное
   подтверждение удаления. Новый Issue создаётся только после нового preview и
   отдельного подтверждения переопубликации; автоматического re-publish нет.
6. После появления GitLab binding баг нельзя вернуть в `Черновик`; ограничение
   действует и в GUI, и на service boundary.

### FR-9: GUI и состояния

1. Настройки GitLab включают origin, CA bundle, token-for-session, список
   профилей, проверку соединения и подготовку labels.
2. Bug dialog включает проект, источник, внешний номер и sync status; в нём
   доступны `Сохранить локально` и `Preview и опубликовать`.
3. `Preview и опубликовать` остаётся в редакторе, поскольку перед публикацией
   должны быть сохранены и проверены все редактируемые поля документа.
4. Main window показывает project и sync status опубликованного бага. Справа от
   `Экспорт` на вкладке баг-репортов находятся синяя кнопка
   `Синхронизировать` и оранжевая `Открыть в GitLab`.
5. `Редактировать` отображается жёлтой. Действие доступно только при выборе
   ровно одного тест-кейса или баг-репорта; ограничение действует также для
   пункта меню и сочетания клавиш.
6. `Синхронизировать` и `Открыть в GitLab` доступны только на вкладке
   баг-репортов, только для одного выбранного опубликованного бага и недоступны
   при множественном выборе. `Открыть в GitLab` дополнительно требует безопасный
   сохранённый Issue URL.
7. Сетевые операции выполняются вне GUI thread; окно остаётся отзывчивым.
8. Ошибка показывает безопасное предметное описание и request ID при наличии,
   но не token, request body, description или имена локальных каталогов. Для
   `401` пользователь видит сообщение о неверном/недействительном PAT вместо
   самостоятельного технического кода; для `404` project — сообщение об
   отсутствии членства или доступа.

## Non-Functional Requirements

### NFR-1: Network boundary

- GitLab располагается в доверенной LAN/VLAN либо на контролируемой
  Self-Managed ноде, доступной через интернет по HTTPS.
- API client обращается только к заранее настроенному origin; origin не содержит
  `/api/v4`, путь проекта или Git remote URL.
- Redirects отключены; URL из ответа GitLab не используется как новый API host.
- TLS verification обязательна. Публичный сертификат проверяется системным
  trust store, внутренний — явно выбранным CA bundle.
- Для internet-facing ноды применяются Private projects, минимальные права,
  ограничение доступа, обновления и мониторинг; для LAN при необходимости
  добавляются firewall/egress controls.
- Webhooks, SMTP, CI runners, cloud object storage, telemetry и GitLab Duo не
  используются приложением и не входят в его integration boundary.

### NFR-2: Security and privacy

- Проекты GitLab только Private.
- Секреты не сохраняются и не логируются.
- Runtime-БД, вложения, build/dist и raw context histories не отслеживаются Git.
- Никакое содержимое артефакта не отправляется до preview и подтверждения.
- Внешние значения проходят length/type validation до записи в БД или GUI.
- Неуправляемое содержимое GitLab не интерпретируется как команда.
- Сохранённый путь вложения перед файловым действием обязан resolve-иться внутри
  текущего `data/attachments`; сохранённый Issue URL перед открытием обязан
  совпадать с настроенным GitLab origin, project path и связанным IID.

### NFR-3: Reliability

- Локальная БД остаётся доступна при любом сбое GitLab.
- Write-запросы не повторяются вслепую.
- `429` учитывает `Retry-After`; фонового retry нет.
- Ошибки `401`, `403`, `404`, `413`, `422`, `429`, `5xx`, timeout, TLS и malformed
  JSON имеют отдельные безопасные состояния.
- Remote и local store не считаются одной атомарной транзакцией; публикация
  реализуется как возобновляемая state machine.

### NFR-4: Performance and UX

- Connect timeout по умолчанию 5 секунд, request timeout 30 секунд.
- Сетевые операции не блокируют Qt event loop.
- Sync получает только конкретный связанный Issue; глобальный импорт не
  выполняется.
- Пользователь всегда видит, идёт ли чтение, запись или upload.

### NFR-5: Compatibility and maintainability

- Текущие v1.0 записи читаются без ручной конвертации.
- Схема managed block имеет явную версию.
- API GitLab изолирован за application adapter.
- Domain mapping и merge logic не зависят от PySide6 widgets.
- HTTP boundary покрывается `httpx.MockTransport`.

## Data and Interfaces

### Local entities for v1.1

Таблицы и ORM-модели созданы в `TASK-GL-001`; validated project-profile и
label-bootstrap service добавлен в `TASK-GL-003`; managed block codec и
resumable publish service добавлены в `TASK-GL-004`; pure three-way merge и
explicit sync service добавлены в `TASK-GL-005`.

- `GitLabProject`: display/customer name, GitLab project ID/path/web URL,
  visibility, active flag, labels readiness timestamps.
- `GitLabBinding`: bug ID, publication-scoped `sync_uid`, project, Issue
  ID/IID/URL, remote timestamp, base snapshot, sync state, last safe error
  metadata. `sync_uid` меняется только при явно подтверждённой публикации нового
  Issue взамен удалённого.
- `GitLabAttachmentBinding`: local attachment, content hash, remote upload
  ID/URL/Markdown and upload timestamp.
- `SchemaMigration`: applied migration identifier and timestamp.

### Sync states

`local_only`, `publishing`, `synced`, `local_changed`, `remote_changed`,
`conflict`, `error`, `remote_missing`.

### External API baseline

- GitLab REST API authentication:
  <https://docs.gitlab.com/api/rest/authentication/>
- Issues API:
  <https://docs.gitlab.com/api/issues/>
- Project Markdown uploads:
  <https://docs.gitlab.com/api/project_markdown_uploads/>
- Labels:
  <https://docs.gitlab.com/api/labels/>
- Projects:
  <https://docs.gitlab.com/api/projects/>
- Offline Self-Managed guidance:
  <https://docs.gitlab.com/topics/offline/quick_start_guide/>
- HTTPX SSL, timeouts и mock transports:
  <https://www.python-httpx.org/advanced/ssl/>,
  <https://www.python-httpx.org/advanced/timeouts/>,
  <https://www.python-httpx.org/advanced/transports/>.

## Edge Cases and Failure Modes

- PAT истёк или не имеет прав к одному из проектов.
- Project перемещён, переименован, архивирован или стал не Private.
- Issue удалён вручную или стал недоступен текущему пользователю.
- Пользователь сменил PAT и не состоит в одном из сохранённых локально
  project profiles.
- Create Issue завершился на сервере, но клиент не получил ответ.
- Upload завершился частично.
- Файл изменился после preview, но до upload.
- Несколько локальных вложений имеют одинаковое имя.
- Remote managed block отсутствует, дублирован или имеет неизвестную версию.
- Remote содержит несколько managed labels одной группы.
- Issue закрыт, но status label остался открытым, или наоборот.
- Локальные часы отличаются от GitLab; сравнение опирается на remote timestamp и
  сохранённый snapshot, а не на локальное время.
- Пользователь закрывает приложение во время сетевой операции.
- В GitLab произошла правка между последним GET и PUT. REST API Issues не даёт
  атомарного compare-and-swap; это документированный остаточный риск.

## Implementation Tasks

Подробный порядок, DoD и команды проверки GitLab v1.1 находятся в
[`SESSION_BRIEF_GITLAB_ISSUES.md`](SESSION_BRIEF_GITLAB_ISSUES.md). План
устранения замечаний первичного security review находится в
[`SESSION_BRIEF_SECURITY_REMEDIATION.md`](SESSION_BRIEF_SECURITY_REMEDIATION.md).
LAN-only формулировки GitLab brief являются историческим baseline; актуальная
политика удалённой Self-Managed ноды задана этим SRS.

| Task | Outcome | Status |
|---|---|---|
| TASK-DOC-001 | SRS, CONTEXT и implementation brief | Implemented locally |
| TASK-SEC-001 | Runtime/user data больше не отслеживаются Git | Local hygiene PASS; commit и remote уже существуют, push status не проверялся |
| TASK-GL-001 | Test foundation и безопасные SQLite migrations | Implemented locally; focused tests PASS |
| TASK-GL-002 | GitLab API client, TLS и session-only token | MockTransport PASS; remote HTTPS USER-CONFIRMED |
| TASK-GL-003 | Project profiles и label bootstrap | Tests PASS; remote labels/board happy path USER-CONFIRMED |
| TASK-GL-004 | Resumable publish и image uploads | Tests PASS; remote publish/upload USER-CONFIRMED |
| TASK-GL-005 | Pull/push и field-level conflicts | Tests PASS; schema/board sync USER-CONFIRMED |
| TASK-GL-006 | PySide6 UX интеграции | Headless GUI suite PASS; основной remote GUI flow USER-CONFIRMED |
| TASK-GL-007 | Package и environment acceptance | Packaging preflight PASS; remote PARTIAL; Windows NOT RUN |
| TASK-SEC-002 | Fail-closed revalidation GitLab project перед sync | Implemented locally; focused/broader non-GUI tests PASS; remote/GUI/CI/Windows NOT RUN |
| TASK-SEC-003 | Literal-safe PDF export недоверенного текста | Implemented locally; focused/broader non-GUI tests PASS; GUI/CI/Windows NOT RUN |
| TASK-SEC-004 | Воспроизводимые и проверяемые dependencies | Implemented locally; clean Linux install/tests PASS; CI/Windows NOT RUN |
| TASK-SEC-005 | Editor-artifact/history и CI secret gate | Implemented locally; tests PASS; live remote history VERIFIED; cleanup/CI execution NOT RUN |
| TASK-SEC-006 | Privacy-safe logging экспорта | Implemented locally; focused/broader non-GUI tests PASS; Windows/CI NOT RUN |
| TASK-SEC-007 | Plain-text GUI и переносимый literal-safe Markdown export | Implemented locally; Markdown/non-GUI tests PASS; GUI/CI/Windows NOT RUN |
| TASK-SEC-008 | Containment attachment paths и точная Issue URL identity перед open | Implemented locally; focused/broader non-GUI tests PASS; GUI/remote/CI/Windows NOT RUN |

## Testing and Acceptance Criteria

### Automated

- Legacy SQLite migration, backup, idempotence and failure rollback.
- Serializer/parser round trip managed block.
- Label and status mappings.
- Three-way merge: local-only, remote-only, non-overlap and conflict.
- URL/origin/TLS validation and secret redaction.
- API responses and failures through `httpx.MockTransport`.
- Publish recovery after uncertain create and partial upload.
- PySide6 draft, preview, progress and conflict UI through `pytest-qt`.

### Manual / environment acceptance

1. Приложение полностью работает при отключённом GitLab.
2. Private project получает labels только после подтверждения.
3. Полный баг с изображением появляется в GitLab без локальных путей.
4. Повтор после timeout не создаёт дубликат.
5. Remote edit синхронизируется локально.
6. Параллельный edit одного поля вызывает conflict dialog.
7. Закрытие работает в обе стороны.
8. После перезапуска PAT запрашивается снова.
9. EXE на чистой Windows-машине проверяет публичный сертификат через системный
   trust store либо доверяет явно выбранному внутреннему CA bundle.
10. Network capture показывает соединения только с настроенным GitLab origin.

Remote evidence 2026-11-30, сообщённый владельцем проекта:

- публикация баг-репортов/вложений на удалённую ноду через интернет —
  **USER-CONFIRMED**;
- синхронизация изменений, представимых текущей managed schema —
  **USER-CONFIRMED**;
- синхронизация перемещения Issue между колонками board после создания labels с
  точными именами из схемы — **USER-CONFIRMED**;
- версия/edition ноды, роль, сертификат, trace/logs, timeout/retry, конфликт,
  outage, restart PAT и network capture — **NOT RECORDED/NOT RUN**.

Это частичное фактическое подтверждение happy path, а не полный воспроизводимый
acceptance report.

Текущий локальный checkout 2026-11-30: ветка `feature`, HEAD
`888846dd792996da66b535af66f2b4e70612d43e`, `origin` настроен на GitHub; факт
push текущего snapshot не проверялся. Runtime/user paths в index отсутствуют.
Исторические denylist, redacted worktree/history secret scan, `compileall` и
`git diff --check` — **PASS** для зафиксированных запусков.

Неграфический изолированный suite 2026-11-30 — **121 passed**. Добавлены
regressions для membership-only project inventory, понятных token/project
ошибок, различимых повреждений managed block, локального закрытия удалённого
Issue, явного re-publish с новым marker и восстановления отсутствующего
`base_snapshot` из проверенного remote Issue. Полный изолированный headless suite
во временном окружении с `libEGL.so.1` из `/tmp` — **137 passed**; системные
библиотеки при этом не изменялись.

Исторический Linux packaging preflight из `TASK-GL-007` остаётся PASS для
зафиксированного в acceptance report snapshot, но bundle после последних
незакоммиченных source-изменений не пересобирался. Реальная legacy/runtime DB,
GitLab CI, систематический remote TLS/role smoke, manual responsiveness, clean
Windows, migration/rollback drill и Windows EXE acceptance — **NOT RUN**.
Подробности исторического LAN-плана:
[`GITLAB_V1_1_ACCEPTANCE.md`](GITLAB_V1_1_ACCEPTANCE.md).

## Known Issues and Risks

### KR-1: Previous publication may remain outside the clean import

Clean import не содержит `dist/data/tms.db`, пользовательские изображения,
build/dist outputs, Python bytecode, raw `context/` или исходную Git history;
denylist не допускает их повторное отслеживание. Сейчас ветка `feature`, HEAD
`888846dd792996da66b535af66f2b4e70612d43e` и GitHub remote уже существуют, но
содержимое внешнего remote и факт push текущего snapshot в этой локальной
проверке не исследовались. Старые blobs могут сохраняться во
внешних clones/caches после предыдущей публикации; их удаление и возможная
privacy/credential remediation требуют отдельного решения.

### KR-2: Automated coverage is limited to TASK-GL-001–006

Добавлены focused tests для backup/migration/idempotence/rollback, ORM schema и
GitLab HTTP boundary через `MockTransport`, validated project profiles,
idempotent label bootstrap, managed block/labels, uncertain create recovery,
resumable uploads, pre-publish label drift, durable attachment removal и
attachment conflict, pure three-way merge, explicit pull/push, conflicts,
Close/Reopen, published-Draft/delete guards, remote deletion и post-PUT control
read. Headless PySide6 regressions запускались в одноразовом окружении; manual
GUI responsiveness, систематические remote failure paths и Windows EXE ещё не
покрыты. Local Linux packaging preflight выполнен, но environment acceptance
остаётся открытой частью `TASK-GL-007`.

### KR-3: Remote GitLab evidence is incomplete

Удалённая GitLab-нода используется через интернет, однако её version/edition,
роль оператора, certificate chain, limits и hardening не зафиксированы в
acceptance report. Happy path подтверждён владельцем, failure/security/Windows
матрица остаётся открытой.

### KR-4: Sync project revalidation — remediated locally

`GitLabSyncService` теперь fail-closed перечитывает remote project и проверяет
ID, path, same-origin URL, Private visibility и `archived=False` до preview
Issue GET, повторно до confirm Issue GET и непосредственно перед возможным PUT.
Project `404` трактуется как потеря membership/access, а не как отсутствующий
Issue; drift и network failures не приводят к Issue mutation. Synthetic
regressions для Public/Internal, archived, path/URL drift, membership loss,
межшагового drift, pre-PUT failure и unchanged Private verified write прошли:
focused `57 passed`, broader service/integration `130 passed`. Remote GitLab,
GUI, CI и Windows EXE для этого изменения — **NOT RUN**.

### KR-5: Literal-safe PDF export — remediated locally

Все artifact-controlled values теперь экранируют `&`, `<`, `>` до
передачи в `reportlab.platypus.Paragraph`; единственная добавляемая
exporter-ом разметка — доверенные `<br/>` для нормализованных
переносов строк. Link/image/font-like payloads не становятся markup и
не инициируют resource reads; attachment images по-прежнему добавляются
отдельным `Image` flowable из explicit attachment path. Synthetic focused
tests — `4 passed`; full non-GUI suite — `140 passed`. GUI, CI и Windows EXE
— **NOT RUN**.

### KR-6: Reproducible dependency graph — remediated locally

Прямой runtime/build и dev/test intent хранится только в `requirements*.in`.
Pinned `uv==0.13.10` генерирует из него два universal Python 3.10+ snapshot с
едиными runtime pins, platform/Python markers, точными transitive versions и
SHA-256 всех разрешённых artifacts. CI устанавливает dev snapshot стандартным
pip с `--require-hashes --only-binary=:all:`; source/Windows команды также
используют hash enforcement, а Windows build запрещает source distributions.
README фиксирует controlled update/review и rollback к предыдущим четырём
manifest/lock files.

На clean Linux Python 3.12.3 установка dev lock, `pip check` и non-GUI suite
прошли (`140 passed`); wheel с заведомо неверным SHA-256 был отклонён до
установки. Повторная генерация дала byte-identical `requirements.txt` и
`requirements-dev.txt`. Реальный GitLab CI и clean Windows install/build —
**NOT RUN**.

### KR-7: Editor/history artifacts and secret gates — remediated locally

Editor swap/save/backup/temp и OS metadata закрыты одновременно `.gitignore` и
tracked-path policy единого `scripts/scan_secrets.py`. Opaque
archives/documents и executable types проверяются по path и основным magic
signatures; heuristic provider-format scan проверяет raw bytes text/binary
worktree и всех locally reachable blobs, редактируя совпадения даже в выводимом
пути. Единый `repository-security` job подключён в `.gitlab-ci.yml`.

Synthetic временные Git repositories подтверждают отклонение swap и обнаружение
credential-like значения в binary/reachable history без значения в stdout или
stderr (`26 passed`); broader non-GUI suite — `166 passed`. Текущие worktree и
локальная reachable history дали 0 findings.

Read-only live `ls-remote` отдельно от cached refs подтвердил внешний `feature`
на `0eaa60b7f338a8fdd7e3ccbbd59d49a0c679f273`; commit добавления удалённого из
tree `docs/.SESSION_BRIEF_GITLAB_ISSUES.md.swp` является его предком. Historical
swap, содержащий environment metadata, поэтому действительно опубликован.
Scanner не нашёл в нём provider-format credential. Cleanup не выполнялся:
history rewrite/force-push остаются отдельным координируемым и явно
авторизуемым решением владельца. Реальный GitLab CI и Windows — **NOT RUN**.

### KR-8: Privacy-safe export logging

`TASK-SEC-006` implemented locally. PDF/DOCX exporters не меняют root
logging policy при импорте. Success/error records содержат только
номер вложения, этап и тип ошибки без raw exception, absolute path,
username, customer filename и artifact content. PDF image loading выполняется
внутри защищённого parser/file stage, а видимое в отчёте error message
не раскрывает customer path/filename. Synthetic focused source tests —
`9 passed`; full non-GUI suite — `171 passed`. Реальные data/attachments и сеть не
использовались; packaged Windows behavior и CI — **NOT RUN**.

### KR-9: Rich-text interpretation and absolute paths in Markdown export

`TASK-SEC-007` implemented locally. Artifact fields теперь имеют plain-text
contract: динамические labels используют `Qt.PlainText`, многострочные editors
не принимают rich text и загружаются через `setPlainText`. Markdown exporter
пропускает каждое artifact-controlled значение через единую entity-based
literal boundary; HTML tags, Markdown links и backtick fences остаются видимым
текстом, а `:` и `-` внутри строки сохраняются как обычные символы.
PNG/JPEG копируются в sibling assets directory под generated именами,
а отчёт содержит только relative percent-encoded references без source path и
customer filename. Focused Markdown tests — `5 passed`; full non-GUI suite —
`181 passed`. GUI regressions добавлены, но не запущены из-за отсутствующей
system `libEGL.so.1`; GUI runtime, CI и Windows EXE — **NOT RUN**.

### KR-10: Persisted attachment paths and browser-open URL identity

`TASK-SEC-008` implemented locally. `Attachment.get_absolute_path()` теперь
возвращает только resolved path внутри текущего `data/attachments`; штатные
relative и legacy-absolute paths внутри каталога сохраняют совместимость, а
absolute/traversal/symlink escape отклоняются. Удаление выполняет проверку до
изменения binding/DB и повторяет её непосредственно перед `unlink`; GitLab
upload и локальное открытие также повторно проверяют путь перед действием.
`Открыть в GitLab` использует общую exact Issue/Work Item identity validation:
HTTPS, настроенный origin, project path и IID. Focused synthetic tests —
`75 passed`; full non-GUI suite — `180 passed`. Реальные runtime data и сеть не
использовались. GUI regression добавлен, но QtWidgets не загрузился без
`libEGL.so.1`; remote GitLab, CI и Windows EXE — **NOT RUN**.

## Decision Records

### DR-1: GitLab Issues, а не Git repository как collaboration backend

GitLab Issue предоставляет командный UI, labels, состояние и вложения. SQLite
остаётся локальным кешем; двоичные базы не синхронизируются Git.

### DR-2: GitLab authoritative after publication

До публикации authoritative local SQLite. После публикации GitLab является
центральным состоянием, а локальные изменения становятся pending до явной sync.

### DR-3: Explicit network only

Нет startup/background sync. Любая передача данных запускается кнопкой и запись
всегда предваряется preview.

### DR-4: Session-only personal PAT

Каждый оператор использует личный токен для персонального GitLab audit. Токен
не сохраняется, даже ценой повторного ввода после запуска.

### DR-5: Free-compatible managed labels

Scoped labels не являются baseline, поскольку требуют Premium/Ultimate.
MyOwnTMS управляет обычными labels с уникальными prefix-группами.

### DR-6: Versioned managed Markdown block

Структурированные поля размещаются в ограниченном блоке, а внешний текст
сохраняется. Повреждённый контракт fail-closed для записи.

### DR-7: Three-way field merge

Последний синхронизированный snapshot позволяет не перезаписывать молча
параллельные изменения. Конфликт разрешается пользователем по каждому полю.

### DR-8: Small embedded SQLite migration runner

Для packaged desktop v1.1 используется последовательный migration registry с
backup и integrity check. Alembic пока не добавляется.

### DR-9: httpx adapter outside GUI thread

HTTP boundary реализуется отдельным adapter, а вызовы выполняются через
`QThreadPool`; mapping и merge logic остаются pure Python.

### DR-10: Массовая синхронизация отложена до v1.2

В v1.1 Sync обрабатывает ровно один выбранный опубликованный баг. Batch preview,
поэлементные конфликты и частичные результаты массовой синхронизации требуют
отдельного UX и реализуются не ранее v1.2.

### DR-11: Доверенный Self-Managed origin вместо LAN-only

Первоначальное ограничение только изолированной LAN заменено фактическим
сценарием удалённой Self-Managed ноды через интернет. Security boundary теперь
опирается на HTTPS, один явно настроенный origin, Private projects, личный PAT с
минимальными правами и явные preview/confirm; произвольные SaaS и дополнительные
origins по-прежнему не поддерживаются.

## Interview Log

- Историческое исходное требование запрещало передачу артефактов в интернет и
  разрешало только LAN.
- На 2026-11-30 владелец разрешил и фактически использует удалённую
  GitLab Self-Managed ноду через интернет; это заменяет LAN-only ограничение.
- Публикация/загрузка, schema-compatible sync и board-переходы через точные
  managed labels подтверждены владельцем.
- Выбран вариант GitLab Issues как центральная модель опубликованных багов.
- Баг первоначально создаёт оператор в MyOwnTMS.
- В v1.1 синхронизируются только баги и изображения.
- Один instance обслуживает несколько проектов заказчиков.
- Заказчик не работает в GitLab.
- Сеть используется только по явной команде.
- Каждый оператор вводит личный PAT; токен действует только текущий сеанс.
- Конфликты разрешаются по полям.
- Comments/assignees остаются в GitLab UI.
- Разрешён быстрый локальный черновик.
- Опубликованный баг не удаляется, пока remote Issue существует; после
  подтверждённого `remote_missing` он сначала закрывается локально и затем может
  быть удалён как локальная копия.
- Label bootstrap выполняется только после preview и подтверждения.
- SRS описывает весь MyOwnTMS и расширение v1.1.
- Точная version/edition/configuration используемой remote-ноды не внесена в
  воспроизводимый acceptance report.
- Для приёма бага добавляются канал и внешний номер без контакта заказчика.
- Очистка отслеживаемых runtime/user files включена как P0 до интеграции.
