import telebot
from openai import OpenAI

from db import SessionLocal
from crud import get_or_create_user, add_message, get_last_messages, clear_history
from config import TELEGRAM_TOKEN, OPENAI_API_KEY

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = "ты чат бот в телеграм, отвечай кратко и по русски. Если что тебя зовут саня"
HISTORY_LIMIT = 20  # сколько последних сообщений хранить в контексте


@bot.message_handler(commands=['start'])
def start(message):
    db = SessionLocal()
    try:
        get_or_create_user(
            db,
            telegram_id=message.from_user.id,
            first_name=message.from_user.first_name,
            username=message.from_user.username
        )
        db.commit()

        bot.send_message(
            message.chat.id,
            f"Привет, {message.from_user.first_name}! Я твой чат бот. Напиши что-нибудь!"
        )
    except Exception as e:
        db.rollback()
        bot.send_message(message.chat.id, "Ошибка при регистрации пользователя 😢")
        print("DB error /start:", e)
    finally:
        db.close()


@bot.message_handler(commands=['help'])
def help_cmd(message):
    bot.send_message(message.chat.id, "Просто напиши сообщение, а я отвечу.\n/clear — очистить историю")


@bot.message_handler(commands=['clear'])
def clear_cmd(message):
    db = SessionLocal()
    try:
        user = get_or_create_user(
            db,
            telegram_id=message.from_user.id,
            first_name=message.from_user.first_name,
            username=message.from_user.username
        )

        deleted = clear_history(db, user.id)
        db.commit()

        bot.send_message(message.chat.id, f"Ок, история очищена (удалено сообщений: {deleted}).")
    except Exception as e:
        db.rollback()
        bot.send_message(message.chat.id, "Не получилось очистить историю 😢")
        print("DB error /clear:", e)
    finally:
        db.close()


@bot.message_handler(content_types=['text'])
def chat_with_ai(message):
    user_text = (message.text or "").strip()
    if not user_text:
        return

    db = SessionLocal()
    try:
        # 1) гарантируем пользователя
        user = get_or_create_user(
            db,
            telegram_id=message.from_user.id,
            first_name=message.from_user.first_name,
            username=message.from_user.username
        )
        db.commit()

        # 2) сохраняем сообщение пользователя
        add_message(db, user.id, "user", user_text)
        db.commit()

        # 3) достаём последние сообщения (контекст)
        history = get_last_messages(db, user.id, limit=HISTORY_LIMIT)

        messages_for_ai = [{"role": "system", "content": SYSTEM_PROMPT}] + [
            {"role": m.role, "content": m.content} for m in history
        ]

        # 4) запрос к OpenAI
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=messages_for_ai
        )

        ai_answer = (response.choices[0].message.content or "").strip()
        if not ai_answer:
            ai_answer = "Не понял 😅"

        # 5) сохраняем ответ ассистента
        add_message(db, user.id, "assistant", ai_answer)
        db.commit()

        bot.send_message(message.chat.id, ai_answer)

    except Exception as e:
        db.rollback()
        bot.send_message(message.chat.id, "Упс, что-то пошло не так 😢")
        print("Ошибка:", e)
    finally:
        db.close()


bot.polling(none_stop=True)
