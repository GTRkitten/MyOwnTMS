# Зависимости и lock-файлы

`requirements.in` и `requirements-dev.in` — единственные редактируемые списки
прямых зависимостей. Сгенерированные `requirements.txt` и
`requirements-dev.txt` фиксируют полный universal graph для Python 3.10+:
точные версии, environment markers для Linux/Windows и SHA-256 каждого
разрешённого package artifact. Обычная установка и CI не требуют `uv` и всегда
используют `pip --require-hashes`; CI и Windows build дополнительно запрещают
source distributions через `--only-binary=:all:`.

Для контролируемого обновления установите `uv==0.13.10` в отдельное окружение,
измените только `*.in`, затем из корня проекта пересоздайте оба snapshot:

```bash
uv pip compile --universal --python-version 3.10 --generate-hashes --upgrade requirements.in --output-file requirements.txt
uv pip compile --universal --python-version 3.10 --generate-hashes --upgrade requirements-dev.in --output-file requirements-dev.txt
```

Проверьте diff обоих lock-файлов, выполните clean install
`python -m pip install --require-hashes --only-binary=:all: -r requirements-dev.txt`,
`python -m pip check` и тесты. Обновление dependency graph оформляется отдельным
reviewable изменением. Rollback — восстановить оба `*.in` и оба сгенерированных
`*.txt` из предыдущего принятого Git snapshot и повторить clean install; не
редактируйте lock-файлы вручную.
