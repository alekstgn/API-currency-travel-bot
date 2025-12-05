"""
Модуль конфигурации приложения.
Загружает переменные окружения из .env файла и валидирует их.
"""
import os
import logging
from typing import Optional
from dotenv import load_dotenv

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Config:
    """Класс для управления конфигурацией приложения."""
    
    def __init__(self):
        """Загружает переменные окружения из .env файла."""
        load_dotenv()
        logger.info("Загрузка конфигурации из .env файла")
    
    def validate(self):
        """
        Проверяет наличие обязательных переменных окружения.
        
        Raises:
            ValueError: Если отсутствуют обязательные переменные.
        """
        required_vars = {
            'TELEGRAM_BOT_TOKEN': 'Токен Telegram бота'
        }
        
        # CURRENCY_API_KEY опционален, так как exchangerate.host может работать без ключа
        optional_vars = {
            'CURRENCY_API_KEY': 'API ключ от exchangerate.host (опционально)'
        }
        
        missing_vars = []
        for var_name, description in required_vars.items():
            if not os.getenv(var_name):
                missing_vars.append(f"{var_name} ({description})")
        
        if missing_vars:
            error_msg = f"Отсутствуют обязательные переменные окружения: {', '.join(missing_vars)}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Проверяем опциональные переменные
        api_key = os.getenv('CURRENCY_API_KEY')
        if api_key:
            logger.info("API ключ найден, будет использован для запросов")
        else:
            logger.info("API ключ не указан, будет использован бесплатный API exchangerate.host")
        
        logger.info("Все обязательные переменные окружения найдены")
    
    def get_token(self) -> str:
        """
        Возвращает токен Telegram бота.
        
        Returns:
            str: Токен бота
        """
        token = os.getenv('TELEGRAM_BOT_TOKEN')
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN не установлен")
        return token
    
    def get_api_key(self) -> Optional[str]:
        """
        Возвращает API ключ от exchangerate.host (опционально).
        
        Returns:
            str или None: API ключ, если установлен
        """
        return os.getenv('CURRENCY_API_KEY')

