"""
Главный модуль приложения Currency Travel Bot.
Точка входа для запуска Telegram бота.
"""
import logging
import sys
from config import Config
from database import Database
from api_client import CurrencyAPIClient
from bot_handlers import BotHandlers
import telebot

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def _setup_bot_commands(bot: telebot.TeleBot):
    """
    Настраивает меню команд бота для удобного доступа к функциям.
    
    Args:
        bot: Экземпляр TeleBot
    """
    from telebot import types
    
    commands = [
        types.BotCommand("start", "🚀 Начать работу с ботом"),
        types.BotCommand("newtrip", "📍 Создать новое путешествие"),
        types.BotCommand("mytrips", "🌍 Мои путешествия"),
        types.BotCommand("balance", "💰 Показать баланс"),
        types.BotCommand("history", "📊 История расходов"),
        types.BotCommand("setrate", "💱 Изменить курс обмена"),
        types.BotCommand("help", "❓ Помощь и инструкции"),
        types.BotCommand("menu", "📱 Главное меню"),
    ]
    
    try:
        bot.set_my_commands(commands)
        logger.info("Команды меню успешно установлены")
    except Exception as e:
        logger.warning(f"Не удалось установить команды меню: {e}")


def main():
    """Главная функция для запуска бота."""
    try:
        logger.info("=" * 50)
        logger.info("Запуск Currency Travel Bot")
        logger.info("=" * 50)
        
        # Загрузка конфигурации
        logger.info("Загрузка конфигурации...")
        config = Config()
        config.validate()
        
        # Получение токенов
        bot_token = config.get_token()
        api_key = config.get_api_key()
        logger.info("Конфигурация загружена успешно")
        
        # Инициализация базы данных
        logger.info("Инициализация базы данных...")
        db = Database()
        logger.info("База данных инициализирована")
        
        # Инициализация API клиента
        logger.info("Инициализация API клиента...")
        api_client = CurrencyAPIClient(api_key)
        logger.info("API клиент инициализирован")
        
        # Создание бота
        logger.info("Создание экземпляра бота...")
        bot = telebot.TeleBot(bot_token)
        logger.info("Бот создан")
        
        # Установка меню команд
        logger.info("Установка меню команд...")
        _setup_bot_commands(bot)
        logger.info("Меню команд установлено")
        
        # Инициализация обработчиков
        logger.info("Инициализация обработчиков...")
        BotHandlers(bot, db, api_client)
        logger.info("Обработчики инициализированы")
        
        # Запуск бота
        logger.info("=" * 50)
        logger.info("Бот запущен и готов к работе!")
        logger.info("=" * 50)
        logger.info("Ожидание сообщений...")
        
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
        
    except ValueError as e:
        logger.error(f"Ошибка конфигурации: {e}")
        logger.error("Проверьте файл .env и убедитесь, что все переменные установлены")
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("=" * 50)
        logger.info("Получен сигнал остановки. Завершение работы...")
        logger.info("=" * 50)
        sys.exit(0)
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

