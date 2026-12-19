#!/bin/bash
# Синхронизирует env_objects.json в C-проект ironcore
set -e
SRC="/home/yura/Desktop/myProjects/ironcore/assets/specs/env_objects.json"
DST="/home/yura/Desktop/myProjects/ironcore_editor_ds/data/assets/specs/env_objects.json}"

if [ ! -f "$SRC" ]; then
    echo "ERROR: $SRC не найден" >&2
    exit 1
fi

cp "$SRC" "$DST"

if diff -q "$SRC" "$DST" > /dev/null; then
    echo "OK: $SRC → $DST"
    sha256sum "$SRC" | cut -d' ' -f1
else
    echo "ERROR: файлы различаются" >&2
    exit 1
fi
