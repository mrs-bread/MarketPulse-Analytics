# MarketPulse Analytics

![Python](https://img.shields.io/badge/Python-3.13-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![DuckDB](https://img.shields.io/badge/DuckDB-Analytics-FFF000)
![Cloud.ru](https://img.shields.io/badge/Cloud.ru-Evolution-21A366)
![Status](https://img.shields.io/badge/Status-Working_prototype-success)

## О проекте

MarketPulse Analytics — облачная информационно-аналитическая система
для сбора, хранения, обработки и интеграции внешних данных
с внутренними бизнес-отчётами.

Индивидуальное задание по дисциплине «Основы облачных технологий».
Вариант 10.

Платформа реализации — Cloud.ru Evolution.

## Основные возможности

- Получение исторических данных из внешних источников.
- Нормализация и кэширование данных.
- Хранение данных в S3-совместимом Object Storage.
- Генерация внутренних данных торгового предприятия.
- Обогащение отчётов посредством SQL LEFT JOIN.
- Анализ бизнес-показателей и внешних факторов.
- Интерактивная визуализация временных рядов.
- Корреляционный анализ методом Пирсона.
- Контроль полноты аналитических данных.
- Экспорт отчётов в CSV, Excel и Parquet.

## Архитектура системы

~~~mermaid
flowchart TD
    A[Open-Meteo] --> E[Python Collectors]
    B[Банк России] --> E
    C[GDELT GKG] --> E
    D[Внутренние данные] --> F[Object Storage]
    E --> F
    F --> G[DuckDB]
    G --> H[Обогащённая витрина]
    H --> F
    F --> I[FastAPI]
    I --> J[MarketPulse Web]
    J --> K[Пользователь]
~~~

## Технологический стек

| Компонент | Технология |
|---|---|
| Облачная платформа | Cloud.ru Evolution |
| Среда разработки | Cloud.ru Notebooks |
| Хранилище | Evolution Object Storage |
| Управление доступом | IAM, Service Account |
| Язык программирования | Python 3.13 |
| Внешние API | Requests |
| Работа с S3 | Boto3 |
| Обработка данных | Pandas, NumPy |
| Аналитическая СУБД | DuckDB |
| Backend | FastAPI, Uvicorn |
| Frontend | HTML, CSS, JavaScript |
| Визуализация | Apache ECharts |
| Экспорт Excel | OpenPyXL |
| Контроль версий | Git, GitHub |

## Источники данных

Исследуемый период: 16.09.2026 — 14.12.2026.

| Набор данных | Источник | Записей |
|---|---|---:|
| Погода | Open-Meteo | 10800 |
| Качество воздуха | Open-Meteo | 10800 |
| Курсы валют | Банк России | 450 |
| Драгоценные металлы | Банк России | 360 |
| Ключевая ставка | Банк России | 90 |
| Новостная статистика | GDELT GKG | 450 |
| Производственный календарь | Календарь РФ | 90 |
| Внутренние продажи | Синтетические данные | 2250 |
| **Итого** | | **25290** |

Города исследования: Москва, Санкт-Петербург, Краснодар,
Ростов-на-Дону и Казань.

## Результаты аналитического обогащения

| Показатель | Значение |
|---|---:|
| Исходных таблиц | 8 |
| Исходных записей | 25290 |
| Записей о продажах | 2250 |
| Исходных столбцов | 15 |
| Итоговых столбцов | 85 |
| Добавленных столбцов | 70 |
| Дубликатов после JOIN | 0 |
| Потерянных записей | 0 |

## Бизнес-показатели

| Показатель | Значение |
|---|---:|
| Продано товаров | 439781 |
| Выручка, руб. | 1030411864.48 |
| Себестоимость, руб. | 705157345.24 |
| Валовая прибыль, руб. | 325254519.24 |
| Маржинальность | 31.57% |

Внутренние продажи являются синтетическими учебными данными.

## Качество данных

| Источник | Полнота |
|---|---:|
| Погода | 100% |
| Качество воздуха | 100% |
| Финансовые показатели | 100% |
| Новостная статистика | 98.89% |

Новостной архив за 14.12.2026 на момент сбора был недоступен.
Отсутствующие наблюдения сохранены как NULL.

## Интерфейс приложения

1. Обзор бизнеса.
2. Метеорология.
3. Экология.
4. Финансы.
5. Информационный фон.
6. Аналитика связей.
7. Отчёты.
8. Мониторинг.

Реализованы интерактивные графики, фильтрация по датам,
городам и категориям, матрица корреляций, пагинация
и экспорт аналитических отчётов.

## Структура проекта

~~~text
MarketPulse-Analytics/
├── analytics/
│   ├── build_report.py
│   └── enrichment.sql
├── collector/
│   ├── sources/
│   │   ├── weather.py
│   │   ├── air_quality.py
│   │   ├── finance.py
│   │   └── news.py
│   └── internal_data.py
├── web/
│   ├── main.py
│   ├── ui.py
│   ├── data_service.py
│   ├── templates/
│   └── static/
├── tests/
├── config.py
├── storage.py
├── requirements.txt
├── .env.example
├── .dockerignore
└── .gitignore
~~~

## Установка

~~~bash
git clone https://github.com/mrs-bread/MarketPulse-Analytics.git
cd MarketPulse-Analytics

python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
cp .env.example .env
~~~

Для работы необходимо создать бакет Object Storage,
сервисный аккаунт и ключ доступа, после чего заполнить .env.

## Конфигурация

~~~ini
S3_ENDPOINT=https://s3.cloud.ru
S3_REGION=ru-central-1
S3_BUCKET=your-bucket-name
S3_ACCESS_KEY=
S3_SECRET_KEY=
~~~

Файл .env содержит конфиденциальные данные
и не должен публиковаться в репозитории.

## Сбор данных

~~~bash
python -m collector.sources.weather
python -m collector.sources.air_quality
python -m collector.sources.finance
python -m collector.sources.news
python -m collector.internal_data
~~~

## Формирование аналитического отчёта

~~~bash
python -m analytics.build_report
~~~

Результаты сохраняются в Object Storage:

- reports/enriched_sales.csv
- reports/enriched_sales.parquet
- reports/enriched_sales.xlsx

## Запуск приложения

~~~bash
python -m uvicorn web.ui:app --host 127.0.0.1 --port 8000
~~~

В Cloud.ru Notebooks доступ осуществляется
через перенаправление порта 8000.

## Тестирование

~~~bash
python -m tests.test_storage
python -m tests.check_api
~~~

Для проверки Backend приложение должно быть запущено.
Тестовые финансовые показатели соответствуют исходному
снимку данных за исследуемый период.

## Особенности и ограничения

- Продажи являются синтетическими.
- Корреляция не означает причинно-следственную связь.
- Новостные категории GDELT могут пересекаться.
- Отсутствующие наблюдения не заменяются нулями.
- Производственный календарь настроен на 2026 год.
- DuckDB и собственный аналитический интерфейс используются
  в связи с ограничениями ресурсных квот Cloud.ru Evolution.
- CI/CD и автоматический сбор по расписанию находятся
  на этапе дальнейшей реализации.

## Источники

- https://cloud.ru/
- https://open-meteo.com/
- https://www.cbr.ru/
- https://www.gdeltproject.org/
- https://duckdb.org/
- https://fastapi.tiangolo.com/
- https://echarts.apache.org/

## Автор

Денис Балашов

Учебный проект, 2026.
