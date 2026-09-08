from telethon import TelegramClient, events
import asyncio

API_ID = 34533309
API_HASH = "483e6976cbe23f54328bbc333be9624b"
PHONE = "+77083732917"

KEYWORDS = ["бот", "bot", "python", "автоматизация", "разработчик", "парсер", "ищу", "нужен", "телеграм", "telegram", "aiogram", "fastapi", "ai агент", "нейросеть", "интеграция", "crm", "скрипт", "парсинг"]
CHANNELS = ["freelancetaverna", "digitaltender", "Koteyka_Freelancer", "pydevjob", "FreeVacanciesIT"]
MY_CHAT_ID = 7784747822

client = TelegramClient("gauflow_session", API_ID, API_HASH)

@client.on(events.NewMessage(chats=CHANNELS))
async def handler(event):
    if not event.message or not event.message.text:
        return

    text_lower = event.message.text.lower()
    
    if any(kw in text_lower for kw in KEYWORDS):
        chat = await event.get_chat()
        msg_link = f"https://t.me/{chat.username}/{event.message.id}" if getattr(chat, 'username', None) else "Закрытый канал"
        
        msg = (
            f"🔥 **Найден новый лид!**\n\n"
            f"{event.message.text}\n\n"
            f"📍 **Ссылка на пост:** {msg_link}"
        )
        
        try:
            await client.send_message(MY_CHAT_ID, msg)
        except Exception as e:
            print(f"Ошибка отправки уведомления: {e}")

async def main():
    await client.start(PHONE)
    print("🚀 Парсер успешно запущен и слушает каналы...")
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
