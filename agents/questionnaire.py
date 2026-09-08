from telegram import InlineKeyboardMarkup, InlineKeyboardButton

STATE_BOT_TYPE = "q_bot_type"
STATE_AUDIENCE = "q_audience"
STATE_FEATURES = "q_features"
STATE_BUDGET   = "q_budget"
STATE_DESC     = "q_desc"

STEPS = [STATE_BOT_TYPE, STATE_AUDIENCE, STATE_FEATURES, STATE_BUDGET, STATE_DESC]

QUESTIONS = {
    STATE_BOT_TYPE: {
        "text": "🤖 Шаг 1/5: Какой тип бота нужен?",
        "options": [
            ("📅 Запись/бронирование", "booking"),
            ("🛒 Магазин/каталог", "shop"),
            ("💬 Поддержка клиентов", "support"),
            ("📊 Опрос/квиз", "quiz"),
            ("⚙️ Другое", "other"),
        ],
        "multi": False,
    },
    STATE_AUDIENCE: {
        "text": "👥 Шаг 2/5: Кто будет пользоваться ботом?",
        "options": [
            ("👤 B2C (клиенты)", "b2c"),
            ("🏢 B2B (партнёры)", "b2b"),
            ("🏠 Внутренний (сотрудники)", "internal"),
        ],
        "multi": False,
    },
    STATE_FEATURES: {
        "text": "⚡ Шаг 3/5: Выберите функции (до 3-х), затем нажмите ✅ Готово",
        "options": [
            ("📅 Запись", "appointment"),
            ("💳 Оплата", "payment"),
            ("🔔 Уведомления", "notifications"),
            ("❓ FAQ", "faq"),
            ("🔗 CRM интеграция", "crm"),
            ("📊 Аналитика", "analytics"),
        ],
        "multi": True,
    },
    STATE_BUDGET: {
        "text": "💰 Шаг 4/5: Ваш бюджет и сроки?",
        "options": [
            ("💰 <5000₽ | ⚡ Срочно (24ч)", "low|urgent"),
            ("💰 5000–15000₽ | 📅 Стандарт (3–5 дней)", "mid|standard"),
            ("💰 >15000₽ | 🐌 Нет дедлайна", "high|relaxed"),
        ],
        "multi": False,
    },
    STATE_DESC: {
        "text": "📝 Шаг 5/5: Опишите ваш бизнес (что делаете, для кого, где)",
        "options": [],
        "multi": False,
    },
}

def make_keyboard(state, selected_features=None):
    selected_features = selected_features or []
    cfg = QUESTIONS[state]
    buttons = []
    for label, value in cfg["options"]:
        if cfg["multi"]:
            prefix = "✅ " if value in selected_features else "⬜ "
            cb = f"qf:{value}"
        else:
            prefix = ""
            cb = f"q:{value}"
        buttons.append([InlineKeyboardButton(prefix + label, callback_data=cb)])
    if cfg["multi"]:
        buttons.append([InlineKeyboardButton("✅ Готово", callback_data="q:done")])
    return InlineKeyboardMarkup(buttons)

def build_task_string(answers):
    bot_types = {
        "booking": "бот для записи/бронирования",
        "shop": "магазин-бот с каталогом",
        "support": "бот поддержки клиентов",
        "quiz": "бот-опросник",
        "other": "Telegram-бот",
    }
    audience_map = {
        "b2c": "для клиентов B2C",
        "b2b": "для партнёров B2B",
        "internal": "для внутреннего использования",
    }
    feature_map = {
        "appointment": "запись/бронирование",
        "payment": "приём оплаты",
        "notifications": "уведомления",
        "faq": "FAQ/ответы на вопросы",
        "crm": "интеграция с CRM",
        "analytics": "аналитика/статистика",
    }
    budget_map = {
        "low|urgent": "бюджет до 5000₽, срочно 24 часа",
        "mid|standard": "бюджет 5000–15000₽, стандартные сроки",
        "high|relaxed": "бюджет выше 15000₽, гибкие сроки",
    }
    bot_type = bot_types.get(answers.get("bot_type", "other"), "Telegram-бот")
    audience = audience_map.get(answers.get("audience", "b2c"), "")
    features = [feature_map.get(f, f) for f in answers.get("features", [])]
    budget = budget_map.get(answers.get("budget", "mid|standard"), "средний бюджет")
    desc = answers.get("desc", "")
    task = f"Создай {bot_type} {audience}."
    if features:
        task += f" Функции: {', '.join(features)}."
    task += f" {budget}."
    if desc:
        task += f" Описание бизнеса: {desc}"
    return task
