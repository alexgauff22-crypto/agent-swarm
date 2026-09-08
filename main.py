import os
import sys
import json
import logging
logging.getLogger("httpx").setLevel(logging.WARNING)  # скрыть токен из логов
import asyncio
from dotenv import load_dotenv
load_dotenv()


from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from core.ai import init_gemini, ask_gemini
from core.error_handler import make_safe_caller
from db import init_db
from agents.questionnaire import STEPS, STATE_BOT_TYPE, STATE_AUDIENCE, STATE_FEATURES, STATE_BUDGET, STATE_DESC, QUESTIONS, make_keyboard, build_task_string
from agents.collector import LeadCollector
from agents.swarm import MarketSwarm
from agents.competitive_analyst import CompetitiveAnalyst

import os
os.makedirs("/home/ubuntu/factory/logs", exist_ok=True)
from logging.handlers import RotatingFileHandler
_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
_root = logging.getLogger()
_root.setLevel(logging.INFO)
_sh = logging.StreamHandler()
_sh.setFormatter(_formatter)
_root.addHandler(_sh)
_fh = RotatingFileHandler("/home/ubuntu/factory/logs/factory_info.log", maxBytes=10*1024*1024, backupCount=5)
_fh.setFormatter(_formatter)
_root.addHandler(_fh)
_eh = RotatingFileHandler("/home/ubuntu/factory/logs/factory_errors.log", maxBytes=5*1024*1024, backupCount=3)
_eh.setLevel(logging.ERROR)
_eh.setFormatter(_formatter)
_root.addHandler(_eh)
logger = logging.getLogger(__name__)
import re as _re

class _TokenFilter(logging.Filter):
    _TOKEN_RE = _re.compile(r'bot\d+:[A-Za-z0-9_-]+')
    def filter(self, record):
        record.msg = self._TOKEN_RE.sub('bot***:HIDDEN', str(record.msg))
        return True

for _h in logging.root.handlers:
    _h.addFilter(_TokenFilter())


BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
safe = make_safe_caller(None, ADMIN_ID)

@safe(fallback_text="Привет! Чем могу помочь?")
async def hello(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Я Factory Bot — AI-ассистент для обработки лидов.")

@safe(fallback_text="Секунду, думаю...")
async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text
    response = await ask_gemini(text, uid)
    await update.message.reply_text(response)

async def on_approve_reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data.startswith("approve:"):
        lead_id = q.data.split(":", 1)[1]
        try:
            with open(f"/tmp/pending_{lead_id}.json") as f:
                data = json.load(f)
            proposal = data.get("proposal", "")
            url = data.get("url", "")
        except Exception as e:
            logger.warning(f"Approve error: {e}")
            proposal, url = "", ""
        await q.edit_message_reply_markup(None)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔗 Открыть заказ", url=url)]]) if url else None
        await q.message.reply_text(f"✅  Одобрено! Скопируй и отправь:\n\n{proposal}", reply_markup=kb)
    elif q.data.startswith("reject:"):
        await q.edit_message_reply_markup(None)
        await q.message.reply_text("❌  Отклонено.")

async def _keep_alive():
    while True:
        await asyncio.sleep(3600)


async def order_cmd(update, context):
    context.user_data["q_answers"] = {}
    context.user_data["q_state"] = STATE_BOT_TYPE
    await update.message.reply_text(
        QUESTIONS[STATE_BOT_TYPE]["text"],
        reply_markup=make_keyboard(STATE_BOT_TYPE)
    )

async def order_callback(update, context):
    q = update.callback_query
    await q.answer()
    data = q.data
    answers = context.user_data.get("q_answers", {})
    state = context.user_data.get("q_state", STATE_BOT_TYPE)

    if data == "q:done":
        idx = STEPS.index(state)
        if idx + 1 < len(STEPS):
            next_state = STEPS[idx + 1]
            context.user_data["q_state"] = next_state
            if next_state == STATE_DESC:
                await q.edit_message_text(QUESTIONS[next_state]["text"])
            else:
                await q.edit_message_text(
                    QUESTIONS[next_state]["text"],
                    reply_markup=make_keyboard(next_state)
                )
        return

    if data.startswith("q:"):
        value = data[2:]
        answers[state] = value
        idx = STEPS.index(state)
        if idx + 1 < len(STEPS):
            next_state = STEPS[idx + 1]
            context.user_data["q_state"] = next_state
            if next_state == STATE_DESC:
                await q.edit_message_text(QUESTIONS[next_state]["text"])
            else:
                await q.edit_message_text(
                    QUESTIONS[next_state]["text"],
                    reply_markup=make_keyboard(next_state)
                )
        context.user_data["q_answers"] = answers
        return

    if data.startswith("qf:"):
        value = data[3:]
        selected = answers.get("features", [])
        if value in selected:
            selected.remove(value)
        else:
            if len(selected) < 3:
                selected.append(value)
        answers["features"] = selected
        await q.edit_message_text(
            QUESTIONS[state]["text"],
            reply_markup=make_keyboard(state, selected)
        )
        context.user_data["q_answers"] = answers
        return

async def order_text_handler(update, context):
    text = update.message.text
    if len(text) < 20:
        await update.message.reply_text("⚠️ Слишком коротко. Напишите подробнее (минимум 20 символов).")
        return
    answers = context.user_data.get("q_answers", {})
    answers["desc"] = text
    context.user_data["q_answers"] = answers
    del context.user_data["q_state"]

    task = build_task_string(answers)
    await update.message.reply_text(f"✅ Бриф собран!\n\nЗапускаю генерацию...")

    try:
        from agents.builder import build_bot
        result = await build_bot(task)
        zip_path = result.get("zip_path", "")
        bot_name = result.get("bot_name", "telegram_bot")
        if zip_path and os.path.exists(zip_path):
            with open(zip_path, "rb") as f:
                await context.bot.send_document(
                    chat_id=update.effective_chat.id,
                    document=f,
                    filename="bot.zip",
                    caption="📦 Готовый проект бота!"
                )
            await update.message.reply_text("⏳ Деплою бота...")
            from agents.deployer import deploy_bot
            deploy = deploy_bot(zip_path, bot_name)
            if deploy["ok"]:
                await update.message.reply_text(
                    f"✅ Бот задеплоен!\n"
                    f"🐳 Контейнер: {deploy['container']}\n"
                    f"🔑 ID: {deploy['id']}"
                )
            else:
                await update.message.reply_text(
                    f"⚠️ Деплой не удался:\n{deploy['error']}"
                )
        else:
            await update.message.reply_text("⚠️ ZIP не найден")
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка генерации: {e}")

async def smart_text(update, context):
    if context.user_data.get("q_state") == STATE_DESC:
        await order_text_handler(update, context)
    else:
        await chat(update, context)

async def main():
    await init_db()
    init_gemini()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    global safe
    safe = make_safe_caller(app.bot, ADMIN_ID)
    app.add_handler(CommandHandler("start", hello))
    app.add_handler(CallbackQueryHandler(on_approve_reject, pattern="^(approve|reject)"))

    async def build_cmd(update, context):
        uid = update.effective_user.id
        if uid != ADMIN_ID:
            return
        task = " ".join(context.args)
        if not task:
            await update.message.reply_text("Использование: /build <описание бота>")
            return
        msg = await update.message.reply_text("🤖 Рой строит бота...")
        try:
            from core.ai import init_gemini
            init_gemini()
            from agents.builder import build_bot
            result = await build_bot(task)
            zip_path = result.get("zip_path", "")
            if zip_path and os.path.exists(zip_path):
                with open(zip_path, "rb") as f:
                    await context.bot.send_document(chat_id=uid, document=f, filename="bot.zip", caption="✅ Бот готов!")
                await msg.delete()
            else:
                await msg.edit_text("⚠️ ZIP не найден: " + str(zip_path))
        except Exception as e:
            await msg.edit_text("❌ Ошибка: " + str(e))

    app.add_handler(CommandHandler("build", build_cmd))
    app.add_handler(CommandHandler("order", order_cmd))
    app.add_handler(CallbackQueryHandler(order_callback, pattern="^q"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, smart_text))
    collector = LeadCollector(bot=app.bot, admin_id=ADMIN_ID)
    try:
        await app.bot.send_message(ADMIN_ID, "🤖 Factory Bot запущен!")
    except Exception:
        pass
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    try:
        await asyncio.gather(collector.start(), _keep_alive(), MarketSwarm(bot=app.bot, admin_id=ADMIN_ID).start(), CompetitiveAnalyst(bot=app.bot, admin_id=ADMIN_ID).start())
    except asyncio.CancelledError:
        pass
    finally:
        await app.stop()
        await app.shutdown()

if __name__ == "__main__":
    asyncio.run(main())
