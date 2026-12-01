# Бриф для следующей сессии: MYOWN-SECURITY-REMEDIATION-001

> Использовать вместе с `docs/CONTEXT.md` и `docs/SRS.md`. За одну сессию
> выполнять ровно одну numbered task, если владелец явно не расширил scope.
> Статус `Planned` не является подтверждением исправления.

## Цель

Устранить пять подтверждённых замечаний первичного read-only security review и
последующие замечания о rich-text/Markdown и persisted path/URL границах
MyOwnTMS, не нарушив
explicit GitLab workflow, offline/local режим, сохранность SQLite-данных,
переносимость Windows EXE и пользовательский контроль над commit/push/remote
history.

Baseline review: ветка `feature`, commit
`0eaa60b7f338a8fdd7e3ccbbd59d49a0c679f273`, 2026-11-30. Найдено:
0 critical, 0 high, 3 medium, 2 low. Кодовые исправления и runtime checks в том
review не выполнялись.

Follow-up review 2026-12-01 добавил F-006: artifact text передавался в
rich-text widgets и Markdown без единой literal boundary, а Markdown-ссылки на
вложения раскрывали абсолютный путь source machine.

Follow-up finding F-007: сохранённый attachment path мог выйти за каталог
вложений при удалении/чтении, а GUI перед открытием сохранённого URL не
проверял точную GitLab Issue identity.

## Scope

- fail-closed revalidation GitLab project для обычного sync;
- literal-safe PDF export недоверенного artifact text;
- воспроизводимое dependency resolution для CI и packaging;
- предотвращение editor artifacts и обязательный repository secret gate;
- privacy-safe logging PDF/DOCX export.
- plain-text GUI contract и literal-safe переносимый Markdown export.
- containment сохранённых attachment paths и точная Issue URL identity перед
  локальным файловым или browser-open действием.

## Out of Scope

- новые пользовательские функции, batch sync и изменение managed schema;
- смена GitLab provider/origin или расширение PAT permissions;
- автоматический download remote attachments;
- deployment, публикация release или изменение production infrastructure;
- commit, push, pull, force-push, history rewrite или remote cleanup без
  отдельного текущего запроса владельца;
- вывод PAT, credential values, artifact contents или необработанных secret
  scanner matches.

## Общие правила выполнения

1. Перед каждой задачей проверить текущие `git status`, branch и HEAD; сохранить
   несвязанные пользовательские изменения.
2. Использовать synthetic fixtures и временную SQLite DB; реальные `data/`,
   клиентские вложения и runtime DB не читать и не копировать в тесты.
3. Начинать с focused regression, затем запускать минимально достаточный broader
   suite. Незапущенные Windows, remote GitLab, CI или packaging gates отмечать
   `NOT RUN`, а не `PASS`.
4. Не ослаблять HTTPS, origin/URL checks, preview/confirm, session-only PAT,
   uncertain-write recovery, three-way merge и published-bug lifecycle guards.
5. После закрытия задачи обновить её Status/Evidence здесь и соответствующий
   `KR-*`/task status в `docs/SRS.md`; `docs/CONTEXT.md` менять только при
   изменении фактического поведения или acceptance status.
6. Внешние current-CVE проверки и live remote verification выполнять только при
   отдельной авторизации сети и целевого ресурса.

## Порядок выполнения

1. `TASK-SEC-002` — закрыть прямой риск отправки данных после project drift.
2. `TASK-SEC-003` — сделать PDF rendering недоверенного текста literal-safe.
3. `TASK-SEC-004` — зафиксировать reproducible dependency supply chain.
4. `TASK-SEC-005` — усилить repository/history preventive gates.
5. `TASK-SEC-006` — убрать чувствительные пути из export logging; выполнять после
   `TASK-SEC-003`, поскольку затрагиваются те же exporters.
6. `TASK-SEC-007` — зафиксировать plain-text GUI contract и переносимый
   literal-safe Markdown export.
7. `TASK-SEC-008` — повторно проверять persisted attachment paths и Issue URL
   непосредственно перед локальным действием.

## TASK-SEC-002 — fail-closed GitLab project revalidation before sync

**Finding:** KR-4 / F-001, MEDIUM.

**Dependencies:** Реализованные `TASK-GL-003` и `TASK-GL-005`.

**Status:** Implemented locally; focused и broader non-GUI service/integration
tests `PASS`. Remote GitLab, GUI, CI и Windows EXE `NOT RUN`.

**Outcome:** Обычная синхронизация не читает как доверенный и не изменяет Issue,
если remote project больше не совпадает с сохранённым Private profile.

**DoD:**

1. До построения sync preview remote project перечитывается и проверяется по ID,
   path, same-origin URL, Private visibility и `archived=False`.
2. Непосредственно перед возможным PUT выполняется повторная revalidation, чтобы
   project drift между preview и confirm завершался fail-closed.
3. Любая ошибка revalidation или network failure не приводит к Issue mutation и
   не подменяется выводом о `remote_missing`.
4. Existing Issue identity, managed block, labels и post-PUT control read
   продолжают проверяться.
5. Добавлены regressions для Public/Internal, archived, path/URL drift,
   membership loss, revalidation failure между preview/confirm и unchanged
   Private happy path.

**Validate with:**

```bash
python3 -m pytest -q -p no:pytest-qt \
  tests/services/test_gitlab_sync_service.py \
  tests/services/test_gitlab_project_service.py
```

Критерий приёмки: во всех drift/error сценариях отсутствует Issue PUT; Private
happy path сохраняет preview, conflict resolution и verified write.

**Evidence (2026-11-30, checkout `fb77a3487567033a4e65d39df79619890fc0d717`
до незакоммиченных изменений задачи):**

- `GitLabSyncService` перечитывает и проверяет project до preview Issue GET,
  повторно до confirm Issue GET и непосредственно перед возможным PUT.
- Synthetic `httpx.MockTransport` regressions покрывают Public/Internal,
  archived, path/URL drift, membership loss, network failure, drift между
  preview/confirm, сбой последней проверки и unchanged Private verified write;
  во всех fail-closed сценариях Issue PUT отсутствует.
- Focused команда задачи через существующий временный venv — `57 passed`:
  `/tmp/myowntms-delete-venv/bin/python -m pytest -q -p no:pytest-qt
  tests/services/test_gitlab_sync_service.py
  tests/services/test_gitlab_project_service.py`.
- Broader non-GUI service/integration suite — `130 passed`:
  `/tmp/myowntms-delete-venv/bin/python -m pytest -q -p no:pytest-qt
  tests/services tests/integrations`.
- Системный `python3 -m pytest ...` не стартовал: в interpreter отсутствует
  `pytest`; это не test failure. Runtime `data/`, реальные вложения и сеть не
  использовались.

## TASK-SEC-003 — literal-safe PDF export

**Finding:** KR-5 / F-002, MEDIUM.

**Dependencies:** Нет; не менять DOCX/Markdown semantics без отдельной причины.

**Status:** Implemented locally; focused и broader non-GUI tests `PASS`.
GUI, CI и Windows EXE `NOT RUN`.

**Outcome:** Текст артефакта не может стать ReportLab markup или external resource
reference; PDF сохраняет ожидаемое визуальное содержание.

**DoD:**

1. Все user/remote-controlled fields проходят единый literal-text boundary до
   передачи в `Paragraph`.
2. Экранируются как минимум `&`, `<`, `>` и markup-like constructs; переносы
   строк обрабатываются предсказуемо.
3. Никакой artifact text не создаёт link/image/font/other ReportLab tags и не
   инициирует чтение local/remote resources.
4. Штатные attachment images продолжают добавляться только существующим
   отдельным image path.
5. Добавлены tests для одиночного и combined export: malformed tags, entities,
   link/image-like payloads, кириллица, multiline text и обычный happy path.

**Validate with:** focused PDF exporter tests на synthetic artifacts во временной
директории, затем соответствующий non-GUI suite. Тест не должен обращаться к
сети или реальным локальным файлам вне temporary directory.

Критерий приёмки: hostile markup отображается буквально, export не падает и не
обращается к указанным в тексте ресурсам.

**Evidence (2026-11-30, checkout `fb77a3487567033a4e65d39df79619890fc0d717`
до незакоммиченных изменений TASK-SEC-002/003):**

- Все artifact-controlled values, передаваемые в `Paragraph`, проходят
  единую границу: `&`, `<`, `>` экранируются, CRLF/CR
  нормализуются, а переносы строк добавляются только как
  доверенные `<br/>`.
- Synthetic tests покрывают single test-case/bug и combined export,
  malformed tags/entities, link/image payloads, кириллицу, multiline и
  normal happy path. Resource reader не вызывается из artifact text;
  штатное attachment image читается только из `tmp_path`.
- Focused: `/tmp/myowntms-sec003-venv/bin/python -m pytest -q -p
  no:pytest-qt tests/export/test_pdf_exporter.py` — `4 passed`.
- Full non-GUI: `/tmp/myowntms-sec003-venv/bin/python -m pytest -q -p
  no:pytest-qt tests --ignore=tests/gui` — `140 passed`.
- Реальные runtime attachments/data и сеть не использовались. GUI, CI и
  Windows EXE — **NOT RUN**.

## TASK-SEC-004 — reproducible dependency supply chain

**Finding:** KR-6 / F-003, MEDIUM.

**Dependencies:** До изменения выбрать и записать одну cross-platform lock
strategy. Новый dependency-management tool требует отдельного согласования,
если он добавляется в проект.

**Status:** Implemented locally; clean Linux install/tests и integrity rejection
`PASS`. GitLab CI и clean Windows install/build `NOT RUN`.

**Outcome:** CI и release build получают один проверяемый dependency graph, а
обновления выполняются отдельным reviewable изменением.

**DoD:**

1. Зафиксирована стратегия для Python 3.10+ и целевых Linux CI/Windows build,
   включая runtime, dev и packaging dependencies.
2. Direct и transitive versions immutable; integrity hashes проверяются там,
   где это поддерживает выбранная стратегия.
3. CI устанавливает зависимости только из зафиксированного graph и не разрешает
   новые версии из одних lower bounds.
4. Source requirements остаются понятным списком intent либо заменяются явно
   документированным эквивалентом; дублирующие источники истины исключены.
5. Описан controlled update workflow и rollback к предыдущему lock snapshot.
6. Проверены clean Linux install/tests и отдельно clean Windows install/build;
   если Windows недоступен, gate остаётся `NOT RUN`.

**Validate with:** выбранная стратегия обязана иметь воспроизводимую clean-install
команду с integrity enforcement; точная команда и версии инструментов фиксируются
в evidence задачи после решения, а не предполагаются заранее.

Критерий приёмки: повторные clean installs разрешают одинаковые версии, а
неожиданный package artifact/version отвергается до tests/build.

**Evidence (2026-12-01, checkout
`8d53c57150f0655a5cf033874460c9c8950111b2` до незакоммиченных изменений
задачи):**

- Выбрана pip-compatible universal lock strategy: `requirements.in` и
  `requirements-dev.in` содержат только direct intent, а сгенерированные
  `requirements.txt`/`requirements-dev.txt` фиксируют exact direct/transitive
  versions, Python/platform markers и SHA-256. Runtime graph одинаков в обоих
  snapshots; dev snapshot добавляет только test dependencies.
- Lock generator — отдельно одобренный и pinned `uv==0.13.10`. Обычная
  установка и CI не зависят от uv: pip запускается с `--require-hashes`; CI и
  Windows build дополнительно используют `--only-binary=:all:`.
- Clean Linux Python 3.12.3 install во временный venv:
  `/tmp/myowntms-sec004-venv/bin/python -m pip install --require-hashes
  --only-binary=:all: -r requirements-dev.txt` — **PASS**; `pip check` —
  `No broken requirements found`.
- Full non-GUI suite из этого clean venv:
  `/tmp/myowntms-sec004-venv/bin/python -m pytest -q -p no:pytest-qt tests
  --ignore=tests/gui` — `140 passed`.
- Synthetic `altgraph==0.17.5` requirement с заведомо неверным SHA-256 был
  загружен из PyPI и отклонён pip сообщением `THESE PACKAGES DO NOT MATCH THE
  HASHES`; package не установлен.
- Повторная генерация документированными командами сохранила byte-identical
  SHA-256 snapshots: `requirements.txt` —
  `ea8be13056813c19e3884a79e0b30c254f430c4f5445999b8cf93abd23298b61`,
  `requirements-dev.txt` —
  `7ff6da11b11b223f075a19d2aabf16b412a712bea4ccf94f04b70ddca66fdd4f`.
- `git diff --check` — **PASS**. Runtime `data/`, реальные вложения и
  существующий `dist/` не использовались. GitLab CI и clean Windows
  install/build — **NOT RUN**.

## TASK-SEC-005 — editor artifacts, reachable history and CI secret gate

**Finding:** KR-7 / F-004, LOW.

**Dependencies:** Локальная preventive часть независима. Любая external history
cleanup зависит от отдельного явного решения владельца.

**Status:** Implemented locally; focused и broader non-GUI tests `PASS`.
Read-only live remote verification подтверждает historical swap во внешнем
`feature`; external cleanup и CI execution `NOT RUN`.

**Outcome:** Новые editor/cache artifacts и provider-format credentials не могут
попасть в commit/CI незамеченными; состояние уже опубликованных refs известно.

**DoD:**

1. `.gitignore` и tracked-path policy единого repository-security gate покрывают
   Nano/Vim/editor swap и другие согласованные transient editor artifacts.
2. Единый redacted repository-security gate запускается в CI и никогда не
   печатает совпавшее значение или credential-like часть пути.
3. Binary handling не создаёт ложное утверждение о полном скане: опасные типы
   либо проверяются безопасно, либо запрещаются path/type policy.
4. Добавлены synthetic regressions для editor artifact и redacted credential
   finding; реальные secrets не используются.
5. Read-only live refs проверены отдельно от cached `origin/*`; зафиксировано,
   присутствует ли historical swap во внешнем remote.
6. Если external cleanup нужен, подготовлен отдельный impact/coordination plan;
   history rewrite, force-push и удаление remote refs в этой задаче без нового
   разрешения не выполняются.

**Validate with:** focused hygiene/secret-gate tests, redaction assertions,
`git diff --check` и review CI configuration. Live remote evidence остаётся
`NOT RUN`, пока сеть и remote не авторизованы.

Критерий приёмки: CI отклоняет synthetic swap/credential fixture без раскрытия
значения, а локальные и live-remote history conclusions явно разделены.

**Evidence (2026-12-01, checkout
`92f49a201d29c682c02e9f6d2ec628b4d7a2a206` до незакоммиченных изменений
задачи):**

- Отдельный `scripts/check_git_hygiene.py` удалён: его tracked-path policy
  перенесена в единый `scripts/scan_secrets.py`. `.gitignore` и этот gate
  блокируют Vim swap, Nano save, editor backup/temp, OS metadata, opaque
  archives/documents и executable types.
- Единый gate проверяет raw bytes text и binary worktree/history blobs,
  определяет основные opaque/container types текущего tree также по magic
  signature после переименования и редактирует provider-format значение даже в
  выводимом пути. `.gitlab-ci.yml` запускает один обязательный
  `repository-security` validate job.
- Synthetic focused regressions используют только временные Git repositories:
  swap отклоняется, provider-shaped credential обнаруживается в binary blob и
  в reachable history, а captured stdout/stderr не содержит значение. Focused:
  `/tmp/myowntms-sec004-venv/bin/python -m pytest -q -p no:pytest-qt
  tests/scripts/test_repository_security_gates.py` — `26 passed`.
- Broader non-GUI suite в том же venv: `/tmp/myowntms-sec004-venv/bin/python
  -m pytest -q -p no:pytest-qt tests --ignore=tests/gui` — `166 passed`.
  `python3 scripts/scan_secrets.py`, `python3 -m compileall -q scripts
  tests/scripts` и `git diff --check` —
  **PASS**; текущие worktree и локально reachable history дали 0 secret
  findings.
- Cached refs и live remote проверены раздельно. Read-only `git ls-remote
  --heads origin` показал внешний `feature` на
  `0eaa60b7f338a8fdd7e3ccbbd59d49a0c679f273`; локальная ancestry-проверка
  подтверждает, что commit добавления swap
  `b87efcad7589f21a31a9f30295958892ac805010` является его предком. Значит
  удалённый из tree `docs/.SESSION_BRIEF_GITLAB_ISSUES.md.swp` присутствует в
  опубликованной истории. Проверка была read-only: fetch/pull/push и изменение
  refs не выполнялись.
- Scanner не обнаружил provider-format credential в swap/history, поэтому
  автоматический history rewrite не оправдан в рамках LOW finding. Если
  владелец решит удалить environment metadata из опубликованной истории,
  отдельный coordination plan: зафиксировать все live heads/tags и affected
  clones, согласовать окно записи, создать recoverable backup refs, удалить
  exact path через reviewable `git filter-repo`, повторить gates на всех refs,
  затем отдельно авторизовать coordinated force-push и re-clone/cache cleanup.
  Ни один из этих destructive/external шагов не выполнялся.
- Реальный GitLab CI job и Windows environment — **NOT RUN**. Полная ancestry
  внешних `dev/main` не загружалась: наличие swap во внешнем remote уже
  подтверждено веткой `feature` без изменения локального object store.

## TASK-SEC-006 — privacy-safe export logging

**Finding:** KR-8 / F-005, LOW.

**Dependencies:** `TASK-SEC-003`, чтобы не создавать конфликтующие изменения в
PDF exporter.

**Status:** Implemented locally; focused и broader non-GUI tests `PASS`.
Packaged Windows behavior `NOT RUN`.

**Outcome:** Export modules не меняют глобальную logging policy и не раскрывают
absolute paths, usernames или customer filenames в штатной диагностике.

**DoD:**

1. Импорт PDF/DOCX exporters не вызывает `logging.basicConfig()` и не включает
   root DEBUG logging.
2. Success/error records не содержат absolute path, attachment filename,
   artifact content или raw exception text с такими значениями.
3. Пользовательское error message остаётся понятным, но не раскрывает путь сверх
   уже выбранной самим пользователем export destination.
4. Добавлены `caplog`-style regressions для success и parser/file error с
   synthetic sensitive-looking paths.
5. Source run и packaged Windows behavior проверены раздельно; Windows gate при
   отсутствии среды остаётся `NOT RUN`.

**Validate with:** focused exporter/logging tests и inspection captured log
records; затем non-GUI suite. Никакие реальные attachment paths не использовать.

Критерий приёмки: captured logs не содержат fixture absolute path или filename,
при этом безопасный тип/этап ошибки остаётся диагностируемым.

**Evidence (2026-12-01, checkout
`0a70f516221b8aca41d3f6ee1659d2876cd013d2` до незакоммиченных изменений
задачи):**

- PDF/DOCX modules больше не вызывают `logging.basicConfig()` и не
  меняют root logger при импорте. Attachment records содержат
  только номер вложения, этап и безопасный тип ошибки; raw
  exception, absolute path, username, filename и artifact content не
  журналируются.
- PDF image принудительно загружается внутри защищённого этапа,
  поэтому parser/file failure не даёт ложную success record. В PDF/DOCX
  отчёт добавляется понятное сообщение с номером вложения без
  customer filename/path.
- Focused source exporter tests: `/tmp/myowntms-sec004-venv/bin/python -m
  pytest -q -p no:pytest-qt tests/export/test_export_logging.py
  tests/export/test_pdf_exporter.py` — `9 passed`. Synthetic regressions покрывают
  PDF/DOCX, single/combined export, success и file error; captured records не
  содержат fixture path, username, filename и artifact content.
- Full non-GUI suite: `/tmp/myowntms-sec004-venv/bin/python -m pytest -q -p
  no:pytest-qt tests --ignore=tests/gui` — `171 passed`. Реальные runtime
  data/attachments и сеть не использовались. Packaged Windows behavior и
  CI — **NOT RUN**.

## TASK-SEC-007 — plain-text GUI and portable Markdown export

**Finding:** KR-9 / F-006, MEDIUM.

**Dependencies:** Нет; контракт GitLab managed block и PDF/DOCX exporters не
изменять.

**Status:** Implemented locally; focused Markdown и broader non-GUI tests
`PASS`. GUI runtime, CI и Windows EXE `NOT RUN`.

**Outcome:** Локальный и полученный из GitLab artifact text остаётся plain text
при просмотре, редактировании и Markdown export; переносимый Markdown не
раскрывает absolute source paths.

**DoD:**

1. Все artifact fields имеют единый plain-text contract; rich-text auto-detect
   в viewer/editor widgets отключён.
2. Загрузка в многострочные editors использует plain-text API, а сохранение
   продолжает читать `toPlainText()` без HTML/Markdown преобразований.
3. Все artifact-controlled values проходят единую Markdown literal boundary;
   HTML tags, Markdown links и backtick fences не становятся разметкой.
4. Markdown images копируются рядом с отчётом под exporter-generated именами и
   получают только relative URL; source path и customer filename не
   сериализуются. Ошибка чтения также не раскрывает путь.
5. Synthetic regressions покрывают test case/bug, single/combined Markdown,
   edit/view round trip, HTML/link/fence payloads, существующее и отсутствующее
   вложение.

**Validate with:** focused Markdown/GUI tests на synthetic artifacts и файлах во
временной директории, затем non-GUI suite. Runtime `data/`, реальные вложения и
сеть не использовать.

Критерий приёмки: значения отображаются буквально и остаются byte-equivalent
после edit/view cycle; Markdown source не содержит fixture absolute path, а
скопированное изображение доступно по relative reference.

**Evidence (2026-12-01, checkout
`30881b94e6401c76b75b4896529f5f99f1a23e74` до незакоммиченных изменений
задачи):**

- `PlainTextLabel` фиксирует `Qt.PlainText`, а `PlainTextEdit` отключает rich
  text и направляет загрузку в `setPlainText`; три artifact dialogs используют
  эти widgets для всех динамических labels и многострочных полей.
- Markdown exporter entity-encodes artifact punctuation до template insertion,
  нормализует переносы и добавляет только доверенный `<br>`. Fenced blocks для
  artifact steps удалены, поэтому user backticks не могут закрыть container.
- PNG/JPEG копируются в `<report>_attachments/attachment_NNN.ext`; Markdown
  содержит percent-encoded relative reference. Source path/customer filename
  отсутствуют и в success, и в missing-file output.
- Focused Markdown tests: `/tmp/myowntms-sec004-venv/bin/python -m pytest -q -p
  no:pytest-qt tests/export/test_md_exporter.py` — `4 passed`.
- Full non-GUI suite: `/tmp/myowntms-sec004-venv/bin/python -m pytest -q -p
  no:pytest-qt tests --ignore=tests/gui` — `175 passed`.
- GUI regressions добавлены, но pytest-qt не дошёл до collection: установленный
  PySide6 не загрузился без system `libEGL.so.1`. GUI runtime, CI и Windows EXE
  — **NOT RUN**. Реальные runtime data/attachments и сеть не использовались.

## TASK-SEC-008 — persisted attachment path and Issue URL action guards

**Finding:** KR-10 / F-007, MEDIUM.

**Dependencies:** Использовать существующий `is_safe_issue_web_url`; не
ослаблять HTTPS, exact project/IID identity и attachment upload validation.

**Status:** Implemented locally; focused и broader non-GUI tests `PASS`.
GUI runtime, remote GitLab, CI и Windows EXE `NOT RUN`.

**Outcome:** Значения path/URL из SQLite повторно считаются недоверенными перед
локальным файловым или browser-open действием; безопасные legacy-вложения и
точный URL связанного Issue/Work Item продолжают работать.

**DoD:**

1. Relative и legacy-absolute attachment paths принимаются только после
   `resolve` и containment внутри текущего `data/attachments`.
2. Absolute/traversal/symlink paths за пределами каталога отклоняются до
   чтения, удаления, локального открытия и изменения DB/binding state.
3. GitLab upload повторно читает attachment только через проверенную границу.
4. `Открыть в GitLab` перед `QDesktopServices.openUrl` проверяет HTTPS,
   configured origin, project path, Issue/Work Item route и связанный IID.
5. Synthetic regressions покрывают unsafe absolute/traversal paths, безопасные
   relative/legacy paths, сохранность внешнего файла/DB row, другой origin и
   штатный exact Work Item URL.

**Validate with:** focused model/service/publish/sync/URL tests, GUI regression
без внешнего браузера, затем non-GUI suite. Runtime `data/`, реальные вложения
и сеть не использовать.

**Evidence (2026-12-01, checkout
`30881b94e6401c76b75b4896529f5f99f1a23e74` до незакоммиченных изменений
задачи):**

- `Attachment.get_absolute_path()` resolve-ит stored path и проверяет
  containment; deletion выполняет preflight до mutation и повторную проверку
  непосредственно перед `unlink`, GitLab publisher — перед `open("rb")`.
- Main window использует существующий exact Issue/Work Item validator перед
  `openUrl`; другой origin отклоняется, exact project/IID URL сохраняется.
- Focused tests: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
  /home/agent/tvorenie/.venv/bin/python -m pytest -q
  tests/services/test_attachment_service.py tests/services/test_gitlab_issue_url.py
  tests/services/test_gitlab_publish_service.py
  tests/services/test_gitlab_sync_service.py` — `75 passed`.
- Full non-GUI suite: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
  /tmp/myowntms-sec004-venv/bin/python -m pytest -q tests
  --ignore=tests/gui` — `180 passed`.
- GUI regression добавлен, но `PySide6.QtWidgets` не импортируется без system
  `libEGL.so.1`; GUI runtime, remote GitLab, CI и Windows EXE — **NOT RUN**.
  Реальные runtime data/attachments и сеть не использовались.

## Общий Definition of Done

Brief закрыт только когда:

1. `TASK-SEC-002`–`TASK-SEC-008` имеют status и evidence, соответствующие реально
   выполненным проверкам.
2. Все семь `KR-*` либо закрыты acceptance evidence, либо содержат точный
   residual risk и `NOT RUN` gates.
3. Focused regressions и согласованный broader suite прошли на одном указанном
   snapshot; CI/Windows/remote evidence не смешаны с local source checks.
4. `git diff --check` и финальный scope review не находят случайных изменений,
   secrets, runtime data или пользовательских артефактов.
5. `docs/SRS.md`, `docs/CONTEXT.md` и этот brief согласованы.
6. Commit/push/remote operations оставлены владельцу проекта.

## Как начать следующую сессию

```text
Прочитай docs/CONTEXT.md, docs/SRS.md и
docs/SESSION_BRIEF_SECURITY_REMEDIATION.md.
Выполни только TASK-SEC-00X. Сохрани пользовательские изменения, не выполняй
commit/push/pull и не изменяй remote/history без отдельного разрешения.
Проведи focused validation из задачи и обнови только её status/evidence.
```
