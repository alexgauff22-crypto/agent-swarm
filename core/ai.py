import os
import asyncio
import logging
from google import genai
from google.genai import types
import anthropic

logger = logging.getLogger(__name__)
client = None

DEFAULT_SYSTEM_PROMPT = """Ты полезный ИИ-ассистент.
Отвечай чётко, по делу, на том языке на котором пишет пользователь.
Будь дружелюбным но профессиональным."""

_system_prompt = DEFAULT_SYSTEM_PROMPT

def init_gemini():
    global client
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set")
    client = genai.Client(api_key=api_key)
    logger.info("Gemini client initialized")

def set_system_prompt(prompt: str):
    global _system_prompt
    _system_prompt = prompt

def get_system_prompt() -> str:
    return _system_prompt

_history = {}

def get_history(user_id: int) -> list:
    return _history.get(user_id, [])

def add_to_history(user_id: int, role: str, text: str):
    if user_id not in _history:
        _history[user_id] = []
    _history[user_id].append({"role": role, "text": text})
    if len(_history[user_id]) > 20:
        _history[user_id] = _history[user_id][-20:]

def clear_history(user_id: int):
    _history[user_id] = []

# Fallback-модели в порядке приоритета
GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]

_working_model = None
_testing_in_progress = False

def get_working_model() -> str:
    """Возвращает закэшированную рабочую модель или первую из списка"""
    global _working_model
    if _working_model:
        return _working_model
    return GEMINI_MODELS[0]

def set_working_model(model: str):
    """Устанавливает рабочую модель вручную"""
    global _working_model
    _working_model = model
    logger.info(f"Установлена рабочая модель: {model}")

async def test_models() -> str:
    """Асинхронно тестирует все модели и возвращает первую рабочую"""
    global _working_model
    if _working_model:
        return _working_model
    
    # Используем рабочую модель или первую из списка
    start_model = get_working_model()
    # Переставляем рабочую модель на первое место
    models = [m for m in GEMINI_MODELS if m != start_model]
    models.insert(0, start_model)
    
    for model in models:
        try:
            # Синхронный вызов в отдельном потоке
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: client.models.generate_content(
                    model=model,
                    contents=[types.Content(role="user", parts=[types.Part(text="hi")])],
                    config=types.GenerateContentConfig(max_output_tokens=5)
                )
            )
            if response and response.text:
                _working_model = model
                logger.info(f"Рабочая модель найдена: {model}")
                return model
        except Exception as e:
            logger.warning(f"Модель {model} недоступна: {str(e)[:100]}")
    
    logger.error("Нет доступных моделей!")
    return GEMINI_MODELS[0]  # Fallback на первую

async def ask_gemini(prompt: str, user_id: int = 0) -> str:
    history = get_history(user_id)
    contents = []
    for msg in history:
        contents.append(types.Content(role=msg["role"], parts=[types.Part(text=msg["text"])]))
    contents.append(types.Content(role="user", parts=[types.Part(text=prompt)]))
    last_error = None
    # Используем рабочую модель или первую из списка
    start_model = get_working_model()
    # Переставляем рабочую модель на первое место
    models = [m for m in GEMINI_MODELS if m != start_model]
    models.insert(0, start_model)
    
    for model in models:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(system_instruction=_system_prompt)
                )
                reply = response.text
                add_to_history(user_id, "user", prompt)
                add_to_history(user_id, "model", reply)
                logger.info(f"Ответ от {model}")
                return reply
            except Exception as e:
                err_str = str(e)
                last_error = e
                if "404" in err_str or "not found" in err_str.lower():
                    logger.warning(f"Модель {model} недоступна (404), пробуем следующую...")
                    break
                if "503" in err_str or "overloaded" in err_str.lower():
                    wait = 3 * (attempt + 1)
                    logger.warning(f"{model} 503, попытка {attempt+1}/3, жду {wait}с")
                    await asyncio.sleep(wait)
                else:
                    logger.warning(f"{model} ошибка: {err_str[:100]}, пробуем следующую модель...")
                    break
    # Claude fallback когда все Gemini модели упали
    try:
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            logger.warning("Gemini недоступен, переключаюсь на Claude...")
            claude = anthropic.Anthropic(api_key=anthropic_key)
            message = claude.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )
            reply = message.content[0].text
            logger.info("Ответ от Claude (fallback)")
            return reply
    except Exception as claude_err:
        logger.error(f"Claude fallback ошибка: {claude_err}")
    raise RuntimeError(f"Gemini и Claude недоступны. Последняя ошибка: {last_error}")


async def generate_with_fallback(prompt: str, system: str = "", max_tokens: int = 2000):
    """Универсальная функция с fallback на Claude. Возвращает объект с .text"""
    import asyncio
    from google.genai import types as gtypes

    class FakeResponse:
        def __init__(self, text): self.text = text

    last_err = None
    for model in GEMINI_MODELS:
        try:
            loop = asyncio.get_event_loop()
            thinking_cfg = gtypes.ThinkingConfig(thinking_budget=0)
            config = gtypes.GenerateContentConfig(max_output_tokens=max_tokens, thinking_config=thinking_cfg)
            if system:
                config = gtypes.GenerateContentConfig(system_instruction=system, max_output_tokens=max_tokens, thinking_config=thinking_cfg)
            response = await loop.run_in_executor(
                None,
                lambda m=model: client.models.generate_content(
                    model=m,
                    contents=[gtypes.Content(role="user", parts=[gtypes.Part(text=prompt)])],
                    config=config
                )
            )
            if response and response.text:
                return response
        except Exception as e:
            last_err = e
            err_str = str(e)
            if "503" in err_str or "overloaded" in err_str.lower():
                logger.warning(f"generate_with_fallback: {model} 503, пробую следующую...")
                continue
            logger.warning(f"generate_with_fallback: {model} ошибка: {err_str[:100]}")
            continue

    # Claude fallback
    try:
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            logger.warning("generate_with_fallback: Gemini упал, переключаюсь на Claude...")
            claude = anthropic.Anthropic(api_key=anthropic_key)
            kwargs = {"model": "claude-sonnet-4-6", "max_tokens": max_tokens,
                      "messages": [{"role": "user", "content": prompt}]}
            if system:
                kwargs["system"] = system
            msg = claude.messages.create(**kwargs)
            logger.info("generate_with_fallback: ответ от Claude")
            return FakeResponse(msg.content[0].text)
    except Exception as ce:
        logger.error(f"generate_with_fallback: Claude ошибка: {ce}")

    raise RuntimeError(f"Все модели недоступны: {last_err}")
