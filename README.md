# Factory — AI Freelance Lead Bot

Telegram-бот для мониторинга заказов на Kwork и FL.ru с AI-генерацией откликов.

## Что делает
- Мониторит Kwork.ru и FL.ru в реальном времени
- AI анализирует каждый заказ
- Генерирует персонализированный отклик
- Кнопки Одобрить/Отклонить в Telegram

## Стек
Python 3.12, aiogram, aiohttp, Google Gemini API, SQLite, systemd

## Агенты
- Scout — сбор лидов
- Router — фильтрация
- Research — анализ задачи
- Estimator — оценка бюджета
- Proposal — генерация отклика
