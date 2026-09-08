import functools
import logging
import traceback
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

def make_safe_caller(bot, admin_id):
    def safe_api_call(fallback_text="Извини, система сейчас перегружена. Попробуй чуть позже."):
        def decorator(func):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    tb = traceback.format_exc()
                    ts = datetime.now(timezone.utc).isoformat()
                    logger.error(
                        "API call failed",
                        extra={
                            "function": func.__name__,
                            "error": str(e),
                            "timestamp": ts,
                        },
                        exc_info=True,
                    )
                    if bot and admin_id:
                        try:
                            alert = (
                                f"🔴 <b>Ошибка: {func.__name__}</b>\n"
                                f"<code>{str(e)[:300]}</code>\n"
                                f"<pre>{tb[-600:]}</pre>\n"
                                f"<i>{ts}</i>"
                            )
                            await bot.send_message(
                                chat_id=admin_id,
                                text=alert,
                                parse_mode="HTML",
                            )
                        except Exception as tg_err:
                            logger.warning("Failed to send Telegram alert", extra={"tg_error": str(tg_err)})
                    return fallback_text
            return wrapper
        return decorator
    return safe_api_call
