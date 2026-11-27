#!/usr/bin/env bash
set -e

echo "Установка зависимостей"
python -m pip install -r requirements.txt

echo "Сборка статических файлов"
python manage.py collectstatic --noinput

echo "Сборка завершена"
