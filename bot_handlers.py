"""
Модуль обработчиков команд и сообщений Telegram бота.
Содержит класс BotHandlers с обработчиками всех команд и сообщений.
"""
import logging
import telebot
from telebot import types
from typing import Optional
from database import Database
from api_client import CurrencyAPIClient, CurrencyAPIError
from models import Trip

logger = logging.getLogger(__name__)

# Словарь для маппинга стран на валюты
COUNTRY_CURRENCY_MAP = {
    'россия': 'RUB',
    'сша': 'USD',
    'америка': 'USD',
    'европа': 'EUR',
    'япония': 'JPY',
    'китай': 'CNY',
    'индия': 'INR',
    'великобритания': 'GBP',
    'англия': 'GBP',
    'канада': 'CAD',
    'австралия': 'AUD',
    'швейцария': 'CHF',
    'турция': 'TRY',
    'бразилия': 'BRL',
    'южная корея': 'KRW',
    'мексика': 'MXN',
    'италия': 'EUR',
    'франция': 'EUR',
    'германия': 'EUR',
    'испания': 'EUR',
    'польша': 'PLN',
    'чехия': 'CZK',
    'тайланд': 'THB',
    'сингапур': 'SGD',
    'оаэ': 'AED',
    'дубай': 'AED',
}


class BotHandlers:
    """Класс для обработки команд и сообщений бота."""
    
    def __init__(self, bot: telebot.TeleBot, db: Database, api_client: CurrencyAPIClient):
        """
        Инициализация обработчиков.
        
        Args:
            bot: Экземпляр TeleBot
            db: Экземпляр Database
            api_client: Экземпляр CurrencyAPIClient
        """
        self.bot = bot
        self.db = db
        self.api_client = api_client
        self.user_states = {}  # Хранит состояние пользователей для многошаговых операций
        
        # Регистрация обработчиков
        self._register_handlers()
        logger.info("Обработчики бота зарегистрированы")
    
    def _register_handlers(self):
        """Регистрирует все обработчики команд и сообщений."""
        # Команды
        self.bot.message_handler(commands=['start'])(self.handle_start)
        self.bot.message_handler(commands=['newtrip'])(self.handle_newtrip)
        self.bot.message_handler(commands=['mytrips'])(self.handle_mytrips)
        self.bot.message_handler(commands=['balance'])(self.handle_balance)
        self.bot.message_handler(commands=['history'])(self.handle_history)
        self.bot.message_handler(commands=['setrate'])(self.handle_setrate)
        self.bot.message_handler(commands=['help'])(self.handle_help)
        self.bot.message_handler(commands=['menu'])(self.handle_menu)
        
        # Callback-обработчики для inline-кнопок
        self.bot.callback_query_handler(func=lambda call: True)(self.handle_callback)
        
        # Обработчик текстовых сообщений
        self.bot.message_handler(func=lambda message: True)(self.handle_message)
    
    def _get_currency_by_country(self, country: str) -> Optional[str]:
        """
        Получает валюту по названию страны.
        
        Args:
            country: Название страны
            
        Returns:
            str: Код валюты или None
        """
        country_lower = country.lower().strip()
        return COUNTRY_CURRENCY_MAP.get(country_lower)
    
    def _extract_number_from_text(self, text: str) -> Optional[float]:
        """
        Извлекает число из текста, игнорируя буквы и другие символы.
        
        Args:
            text: Текст, из которого нужно извлечь число
            
        Returns:
            float или None, если число не найдено
        """
        import re
        # Сначала пытаемся распарсить как простое число
        try:
            # Убираем пробелы и пробуем распарсить напрямую
            cleaned = text.strip().replace(',', '.').replace(' ', '')
            # Проверяем, что это только число (возможно с точкой)
            if re.match(r'^-?\d+\.?\d*$', cleaned):
                return float(cleaned)
        except (ValueError, AttributeError):
            pass
        
        # Если не получилось, ищем числа в тексте (включая десятичные)
        # Паттерн: число с возможной десятичной частью (точка или запятая)
        pattern = r'\d+[.,]\d+|\d+'
        matches = re.findall(pattern, text)
        
        if matches:
            # Берем последнее найденное число (обычно это курс или сумма)
            # Если есть десятичное число, предпочитаем его
            decimal_numbers = [m for m in matches if '.' in m or ',' in m]
            if decimal_numbers:
                number_str = decimal_numbers[-1].replace(',', '.')
            else:
                number_str = matches[-1]
            try:
                return float(number_str)
            except ValueError:
                return None
        return None
    
    def _get_main_menu_keyboard(self) -> types.InlineKeyboardMarkup:
        """Создает клавиатуру главного меню."""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton("📍 Создать путешествие", callback_data="new_trip"),
            types.InlineKeyboardButton("🌍 Мои путешествия", callback_data="my_trips")
        )
        keyboard.add(
            types.InlineKeyboardButton("💰 Баланс", callback_data="balance"),
            types.InlineKeyboardButton("📊 История", callback_data="history")
        )
        keyboard.add(
            types.InlineKeyboardButton("💱 Изменить курс", callback_data="set_rate"),
            types.InlineKeyboardButton("❓ Помощь", callback_data="help")
        )
        return keyboard
    
    def _send_message(self, chat_id: int, text: str, parse_mode: str = 'HTML', 
                     reply_markup: types.InlineKeyboardMarkup = None):
        """
        Отправляет сообщение без цитирования.
        
        Args:
            chat_id: ID чата
            text: Текст сообщения
            parse_mode: Режим парсинга (HTML/Markdown)
            reply_markup: Клавиатура (опционально)
        """
        return self.bot.send_message(
            chat_id,
            text,
            parse_mode=parse_mode,
            reply_markup=reply_markup
        )
    
    def handle_start(self, message: types.Message):
        """Обработчик команды /start."""
        try:
            user_id = message.from_user.id
            
            # Создаем пользователя, если его еще нет
            user = self.db.get_user(user_id)
            if not user:
                user = self.db.create_user(user_id)
                logger.info(f"Создан новый пользователь: {user_id}")
            
            welcome_text = (
                "👋 <b>Добро пожаловать в Currency Travel Bot!</b>\n\n"
                "🌍 <b>Ваш помощник в путешествиях</b>\n\n"
                "Я помогу вам:\n"
                "• 💱 Автоматически конвертировать валюты\n"
                "• 📊 Отслеживать все расходы\n"
                "• 💰 Контролировать баланс в реальном времени\n"
                "• 📈 Анализировать траты по путешествиям\n\n"
                "🚀 <b>Быстрый старт:</b>\n"
                "1. Создайте путешествие через /newtrip\n"
                "2. Отправляйте числа в чат для добавления расходов\n"
                "3. Следите за балансом через /balance\n\n"
                "💡 Используйте меню команд (/) или кнопки ниже:"
            )
            
            self._send_message(
                message.chat.id,
                welcome_text,
                reply_markup=self._get_main_menu_keyboard()
            )
            logger.info(f"Пользователь {user_id} использовал команду /start")
        except Exception as e:
            logger.error(f"Ошибка в handle_start: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_newtrip(self, message: types.Message):
        """Обработчик команды /newtrip."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                user = self.db.create_user(user_id)
            
            self.user_states[user_id] = {'step': 'trip_name'}
            self._send_message(
                message.chat.id,
                "📍 <b>Создание нового путешествия</b>\n\n"
                "Введите название путешествия:"
            )
            logger.info(f"Пользователь {user_id} начал создание путешествия")
        except Exception as e:
            logger.error(f"Ошибка в handle_newtrip: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_mytrips(self, message: types.Message):
        """Обработчик команды /mytrips."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                self._send_message(message.chat.id, "❌ Сначала используйте команду /start")
                return
            
            trips = self.db.get_user_trips(user.user_id)
            if not trips:
                self._send_message(
                    message.chat.id,
                    "📭 У вас пока нет путешествий.\n"
                    "Создайте новое путешествие через команду /newtrip",
                    reply_markup=self._get_main_menu_keyboard()
                )
                return
            
            keyboard = types.InlineKeyboardMarkup(row_width=1)
            for trip in trips:
                active_mark = "✅ " if trip.is_active else ""
                button_text = f"{active_mark}{trip.name} ({trip.from_country} → {trip.to_country})"
                keyboard.add(
                    types.InlineKeyboardButton(button_text, callback_data=f"select_trip_{trip.id}")
                )
            
            self._send_message(
                message.chat.id,
                "🌍 <b>Ваши путешествия:</b>\n\n"
                "Выберите путешествие для просмотра:",
                reply_markup=keyboard
            )
            logger.info(f"Пользователь {user_id} запросил список путешествий")
        except Exception as e:
            logger.error(f"Ошибка в handle_mytrips: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_balance(self, message: types.Message):
        """Обработчик команды /balance."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                self._send_message(message.chat.id, "❌ Сначала используйте команду /start")
                return
            
            trip = self.db.get_active_trip(user.user_id)
            if not trip:
                self._send_message(
                    message.chat.id,
                    "❌ У вас нет активного путешествия.\n"
                    "Создайте новое через команду /newtrip",
                    reply_markup=self._get_main_menu_keyboard()
                )
                return
            
            spent = trip.initial_amount_home - trip.current_balance_home
            spent_percent = (spent / trip.initial_amount_home * 100) if trip.initial_amount_home > 0 else 0
            
            balance_text = (
                f"💰 <b>Баланс путешествия: {trip.name}</b>\n\n"
                f"📍 Маршрут: {trip.from_country} → {trip.to_country}\n"
                f"💱 Курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                f"💵 <b>Текущий баланс:</b>\n"
                f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                f"• {trip.current_balance_foreign:.2f} {trip.to_currency}\n\n"
                f"📊 Потрачено: {spent:.2f} {trip.from_currency} ({spent_percent:.1f}%)"
            )
            
            self._send_message(
                message.chat.id,
                balance_text,
                reply_markup=self._get_main_menu_keyboard()
            )
            logger.info(f"Пользователь {user_id} запросил баланс путешествия {trip.id}")
        except Exception as e:
            logger.error(f"Ошибка в handle_balance: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_history(self, message: types.Message):
        """Обработчик команды /history."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                self._send_message(message.chat.id, "❌ Сначала используйте команду /start")
                return
            
            trip = self.db.get_active_trip(user.user_id)
            if not trip:
                self._send_message(
                    message.chat.id,
                    "❌ У вас нет активного путешествия.\n"
                    "Создайте новое через команду /newtrip",
                    reply_markup=self._get_main_menu_keyboard()
                )
                return
            
            expenses = self.db.get_trip_expenses(trip.id)
            total_expenses = self.db.get_total_expenses(trip.id)
            spent_percent = (total_expenses / trip.initial_amount_home * trip.exchange_rate * 100) if trip.initial_amount_home > 0 else 0
            
            if not expenses:
                history_text = (
                    f"📊 <b>История расходов: {trip.name}</b>\n\n"
                    "Пока нет расходов.\n"
                    "Просто отправьте число в чат, чтобы добавить расход!"
                )
            else:
                history_text = f"📊 <b>История расходов: {trip.name}</b>\n\n"
                for i, expense in enumerate(expenses[:10], 1):  # Показываем последние 10
                    desc = f" - {expense.description}" if expense.description else ""
                    history_text += (
                        f"{i}. {expense.amount_foreign:.2f} {trip.to_currency} "
                        f"({expense.amount_home:.2f} {trip.from_currency}){desc}\n"
                    )
                
                if len(expenses) > 10:
                    history_text += f"\n... и еще {len(expenses) - 10} расходов\n"
                
                history_text += (
                    f"\n💵 <b>Всего потрачено:</b>\n"
                    f"• {total_expenses:.2f} {trip.to_currency}\n"
                    f"• {total_expenses / trip.exchange_rate:.2f} {trip.from_currency}\n"
                    f"• {spent_percent:.1f}% от начальной суммы"
                )
            
            self._send_message(
                message.chat.id,
                history_text,
                reply_markup=self._get_main_menu_keyboard()
            )
            logger.info(f"Пользователь {user_id} запросил историю расходов путешествия {trip.id}")
        except Exception as e:
            logger.error(f"Ошибка в handle_history: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_setrate(self, message: types.Message):
        """Обработчик команды /setrate."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                self._send_message(message.chat.id, "❌ Сначала используйте команду /start")
                return
            
            trip = self.db.get_active_trip(user.user_id)
            if not trip:
                self._send_message(
                    message.chat.id,
                    "❌ У вас нет активного путешествия.\n"
                    "Создайте новое через команду /newtrip",
                    reply_markup=self._get_main_menu_keyboard()
                )
                return
            
            self.user_states[user_id] = {'step': 'set_rate', 'trip_id': trip.id}
            self._send_message(
                message.chat.id,
                f"💱 <b>Изменение курса обмена</b>\n\n"
                f"Текущий курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                f"Введите новый курс обмена (число):"
            )
            logger.info(f"Пользователь {user_id} начал изменение курса для путешествия {trip.id}")
        except Exception as e:
            logger.error(f"Ошибка в handle_setrate: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_help(self, message: types.Message):
        """Обработчик команды /help."""
        try:
            help_text = (
                "❓ <b>Помощь по использованию бота</b>\n\n"
                "📋 <b>Основные команды:</b>\n"
                "• /start - Начать работу с ботом\n"
                "• /newtrip - Создать новое путешествие\n"
                "• /mytrips - Просмотреть все путешествия\n"
                "• /balance - Показать баланс активного путешествия\n"
                "• /history - История расходов\n"
                "• /setrate - Изменить курс обмена\n"
                "• /menu - Открыть главное меню\n"
                "• /help - Показать эту справку\n\n"
                "💡 <b>Как использовать:</b>\n\n"
                "1️⃣ <b>Создание путешествия:</b>\n"
                "   Используйте /newtrip или кнопку '📍 Создать путешествие'\n"
                "   Следуйте инструкциям бота\n\n"
                "2️⃣ <b>Добавление расходов:</b>\n"
                "   Просто отправьте число в чат (например: 100)\n"
                "   Бот автоматически конвертирует в вашу валюту\n"
                "   Подтвердите расход кнопкой ✅\n\n"
                "3️⃣ <b>Просмотр баланса:</b>\n"
                "   Используйте /balance или кнопку '💰 Баланс'\n"
                "   Увидите баланс в обеих валютах\n\n"
                "4️⃣ <b>История расходов:</b>\n"
                "   Используйте /history или кнопку '📊 История'\n"
                "   Просмотрите все ваши расходы\n\n"
                "💱 <b>Конвертация валют:</b>\n"
                "Бот автоматически получает актуальные курсы валют\n"
                "через API exchangerate.host\n\n"
                "❓ <b>Нужна помощь?</b>\n"
                "Если возникли вопросы, используйте команду /menu\n"
                "для быстрого доступа ко всем функциям."
            )
            
            self._send_message(
                message.chat.id,
                help_text,
                reply_markup=self._get_main_menu_keyboard()
            )
            logger.info(f"Пользователь {message.from_user.id} запросил помощь")
        except Exception as e:
            logger.error(f"Ошибка в handle_help: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_menu(self, message: types.Message):
        """Обработчик команды /menu - показывает главное меню."""
        try:
            user_id = message.from_user.id
            user = self.db.get_user(user_id)
            if not user:
                user = self.db.create_user(user_id)
            
            menu_text = (
                "📱 <b>Главное меню</b>\n\n"
                "Выберите действие:"
            )
            
            self._send_message(
                message.chat.id,
                menu_text,
                reply_markup=self._get_main_menu_keyboard()
            )
            logger.info(f"Пользователь {user_id} открыл главное меню")
        except Exception as e:
            logger.error(f"Ошибка в handle_menu: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")
    
    def handle_callback(self, call: types.CallbackQuery):
        """Обработчик callback-запросов от inline-кнопок."""
        try:
            user_id = call.from_user.id
            data = call.data
            
            if data == "new_trip":
                self.user_states[user_id] = {'step': 'trip_name'}
                self.bot.edit_message_text(
                    "📍 <b>Создание нового путешествия</b>\n\n"
                    "Введите название путешествия:",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode='HTML'
                )
            
            elif data == "my_trips":
                user = self.db.get_user(user_id)
                if not user:
                    self.bot.answer_callback_query(call.id, "Сначала используйте /start")
                    return
                
                trips = self.db.get_user_trips(user.user_id)
                if not trips:
                    self.bot.edit_message_text(
                        "📭 У вас пока нет путешествий.\n"
                        "Создайте новое путешествие через команду /newtrip",
                        call.message.chat.id,
                        call.message.message_id,
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                keyboard = types.InlineKeyboardMarkup(row_width=1)
                for trip in trips:
                    active_mark = "✅ " if trip.is_active else ""
                    button_text = f"{active_mark}{trip.name} ({trip.from_country} → {trip.to_country})"
                    keyboard.add(
                        types.InlineKeyboardButton(button_text, callback_data=f"select_trip_{trip.id}")
                    )
                
                self.bot.edit_message_text(
                    "🌍 <b>Ваши путешествия:</b>\n\n"
                    "Выберите путешествие для просмотра:",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode='HTML',
                    reply_markup=keyboard
                )
            
            elif data == "balance":
                user = self.db.get_user(user_id)
                if not user:
                    self.bot.answer_callback_query(call.id, "Сначала используйте /start")
                    return
                
                trip = self.db.get_active_trip(user.user_id)
                if not trip:
                    self.bot.edit_message_text(
                        "❌ У вас нет активного путешествия.\n"
                        "Создайте новое через команду /newtrip",
                        call.message.chat.id,
                        call.message.message_id,
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                spent = trip.initial_amount_home - trip.current_balance_home
                spent_percent = (spent / trip.initial_amount_home * 100) if trip.initial_amount_home > 0 else 0
                
                balance_text = (
                    f"💰 <b>Баланс путешествия: {trip.name}</b>\n\n"
                    f"📍 Маршрут: {trip.from_country} → {trip.to_country}\n"
                    f"💱 Курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                    f"💵 <b>Текущий баланс:</b>\n"
                    f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                    f"• {trip.current_balance_foreign:.2f} {trip.to_currency}\n\n"
                    f"📊 Потрачено: {spent:.2f} {trip.from_currency} ({spent_percent:.1f}%)"
                )
                
                self.bot.edit_message_text(
                    balance_text,
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode='HTML',
                    reply_markup=self._get_main_menu_keyboard()
                )
            
            elif data == "history":
                self.bot.answer_callback_query(call.id)
                # Используем команду для обработки
                fake_message = types.Message(
                    message_id=call.message.message_id,
                    from_user=call.from_user,
                    date=call.message.date,
                    chat=call.message.chat,
                    content_type='text',
                    options={},
                    json_string=''
                )
                fake_message.text = '/history'
                self.handle_history(fake_message)
            
            elif data == "set_rate":
                user = self.db.get_user(user_id)
                if not user:
                    self.bot.answer_callback_query(call.id, "Сначала используйте /start")
                    return
                
                trip = self.db.get_active_trip(user.user_id)
                if not trip:
                    self.bot.edit_message_text(
                        "❌ У вас нет активного путешествия.\n"
                        "Создайте новое через команду /newtrip",
                        call.message.chat.id,
                        call.message.message_id,
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                self.user_states[user_id] = {'step': 'set_rate', 'trip_id': trip.id}
                self.bot.edit_message_text(
                    f"💱 <b>Изменение курса обмена</b>\n\n"
                    f"Текущий курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                    f"Введите новый курс обмена (число):",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode='HTML'
                )
            
            elif data == "help":
                help_text = (
                    "❓ <b>Помощь по использованию бота</b>\n\n"
                    "📋 <b>Основные команды:</b>\n"
                    "• /start - Начать работу с ботом\n"
                    "• /newtrip - Создать новое путешествие\n"
                    "• /mytrips - Просмотреть все путешествия\n"
                    "• /balance - Показать баланс активного путешествия\n"
                    "• /history - История расходов\n"
                    "• /setrate - Изменить курс обмена\n"
                    "• /menu - Открыть главное меню\n"
                    "• /help - Показать эту справку\n\n"
                    "💡 <b>Как использовать:</b>\n\n"
                    "1️⃣ <b>Создание путешествия:</b>\n"
                    "   Используйте /newtrip или кнопку '📍 Создать путешествие'\n"
                    "   Следуйте инструкциям бота\n\n"
                    "2️⃣ <b>Добавление расходов:</b>\n"
                    "   Просто отправьте число в чат (например: 100)\n"
                    "   Бот автоматически конвертирует в вашу валюту\n"
                    "   Подтвердите расход кнопкой ✅\n\n"
                    "3️⃣ <b>Просмотр баланса:</b>\n"
                    "   Используйте /balance или кнопку '💰 Баланс'\n"
                    "   Увидите баланс в обеих валютах\n\n"
                    "4️⃣ <b>История расходов:</b>\n"
                    "   Используйте /history или кнопку '📊 История'\n"
                    "   Просмотрите все ваши расходы\n\n"
                    "💱 <b>Конвертация валют:</b>\n"
                    "Бот автоматически получает актуальные курсы валют\n"
                    "через API exchangerate.host\n\n"
                    "❓ <b>Нужна помощь?</b>\n"
                    "Если возникли вопросы, используйте команду /menu\n"
                    "для быстрого доступа ко всем функциям."
                )
                
                self.bot.edit_message_text(
                    help_text,
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode='HTML',
                    reply_markup=self._get_main_menu_keyboard()
                )
                self.bot.answer_callback_query(call.id, "Справка")
            
            elif data.startswith("select_trip_"):
                trip_id = int(data.split("_")[-1])
                user = self.db.get_user(user_id)
                if not user:
                    self.bot.answer_callback_query(call.id, "Ошибка")
                    return
                
                self.db.set_active_trip(user.user_id, trip_id)
                trip = self.db.get_trip(trip_id)
                
                if trip:
                    spent = trip.initial_amount_home - trip.current_balance_home
                    spent_percent = (spent / trip.initial_amount_home * 100) if trip.initial_amount_home > 0 else 0
                    
                    trip_text = (
                        f"✅ <b>Активное путешествие: {trip.name}</b>\n\n"
                        f"📍 Маршрут: {trip.from_country} → {trip.to_country}\n"
                        f"💱 Курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                        f"💵 <b>Текущий баланс:</b>\n"
                        f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                        f"• {trip.current_balance_foreign:.2f} {trip.to_currency}\n\n"
                        f"📊 Потрачено: {spent:.2f} {trip.from_currency} ({spent_percent:.1f}%)"
                    )
                    
                    self.bot.edit_message_text(
                        trip_text,
                        call.message.chat.id,
                        call.message.message_id,
                        parse_mode='HTML',
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    self.bot.answer_callback_query(call.id, f"Путешествие '{trip.name}' активировано")
            
            elif data.startswith("confirm_expense_"):
                # Подтверждение расхода
                parts = data.split("_")
                amount_foreign = float(parts[2])
                trip_id = int(parts[3])
                
                trip = self.db.get_trip(trip_id)
                if not trip:
                    self.bot.answer_callback_query(call.id, "Путешествие не найдено")
                    return
                
                if amount_foreign > trip.current_balance_foreign:
                    self.bot.answer_callback_query(call.id, "Недостаточно средств")
                    return
                
                try:
                    amount_home = self.api_client.convert_currency(
                        amount_foreign,
                        trip.to_currency,
                        trip.from_currency
                    )
                    
                    self.db.add_expense(trip_id, amount_foreign, amount_home)
                    
                    # Обновляем trip после добавления расхода
                    trip = self.db.get_trip(trip_id)
                    
                    self.bot.edit_message_text(
                        f"✅ <b>Расход добавлен!</b>\n\n"
                        f"💵 {amount_foreign:.2f} {trip.to_currency} = {amount_home:.2f} {trip.from_currency}\n\n"
                        f"💰 <b>Новый баланс:</b>\n"
                        f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                        f"• {trip.current_balance_foreign:.2f} {trip.to_currency}",
                        call.message.chat.id,
                        call.message.message_id,
                        parse_mode='HTML',
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    self.bot.answer_callback_query(call.id, "Расход добавлен")
                    logger.info(f"Пользователь {user_id} добавил расход {amount_foreign} {trip.to_currency}")
                except CurrencyAPIError as e:
                    self.bot.answer_callback_query(call.id, f"Ошибка API: {str(e)}")
            
            elif data.startswith("cancel_expense_"):
                self.bot.edit_message_text(
                    "❌ Расход отменен",
                    call.message.chat.id,
                    call.message.message_id
                )
                self.bot.answer_callback_query(call.id, "Отменено")
            
            else:
                self.bot.answer_callback_query(call.id)
        
        except Exception as e:
            logger.error(f"Ошибка в handle_callback: {e}")
            self.bot.answer_callback_query(call.id, "Произошла ошибка")
    
    def handle_message(self, message: types.Message):
        """Обработчик текстовых сообщений."""
        try:
            user_id = message.from_user.id
            text = message.text.strip()
            
            # Проверяем, есть ли у пользователя активное состояние (создание путешествия, изменение курса)
            if user_id in self.user_states:
                state = self.user_states[user_id]
                step = state.get('step')
                
                if step == 'trip_name':
                    state['trip_name'] = text
                    state['step'] = 'from_country'
                    self._send_message(
                        message.chat.id,
                        f"📍 Название: <b>{text}</b>\n\n"
                        "Введите страну отправления (например: Россия):"
                    )
                    return
                
                elif step == 'from_country':
                    from_currency = self._get_currency_by_country(text)
                    if not from_currency:
                        self._send_message(
                            message.chat.id,
                            f"❌ Не удалось определить валюту для страны '{text}'.\n"
                            "Попробуйте ввести другое название или код валюты (3 буквы):"
                        )
                        return
                    
                    state['from_country'] = text
                    state['from_currency'] = from_currency
                    state['step'] = 'to_country'
                    self._send_message(
                        message.chat.id,
                        f"📍 Страна отправления: <b>{text}</b> ({from_currency})\n\n"
                        "Введите страну назначения (например: Италия):"
                    )
                    return
                
                elif step == 'to_country':
                    to_currency = self._get_currency_by_country(text)
                    if not to_currency:
                        self._send_message(
                            message.chat.id,
                            f"❌ Не удалось определить валюту для страны '{text}'.\n"
                            "Попробуйте ввести другое название или код валюты (3 буквы):"
                        )
                        return
                    
                    state['to_country'] = text
                    state['to_currency'] = to_currency
                    state['step'] = 'get_rate'
                    
                    # Получаем курс с API
                    try:
                        rate = self.api_client.get_exchange_rate(
                            state['from_currency'],
                            state['to_currency']
                        )
                        state['exchange_rate'] = rate
                        state['step'] = 'confirm_rate'
                        
                        self._send_message(
                            message.chat.id,
                            f"📍 Страна назначения: <b>{text}</b> ({to_currency})\n\n"
                            f"💱 Получен курс обмена:\n"
                            f"1 {state['from_currency']} = {rate:.6f} {state['to_currency']}\n\n"
                            "Подходит ли этот курс? (да/нет)\n"
                            "Или введите свой курс (число):"
                        )
                    except CurrencyAPIError as e:
                        self._send_message(
                            message.chat.id,
                            f"❌ Ошибка при получении курса: {str(e)}\n\n"
                            "Введите курс обмена вручную (число):"
                        )
                        state['step'] = 'manual_rate'
                    return
                
                elif step == 'confirm_rate':
                    text_lower = text.lower()
                    if text_lower in ['да', 'yes', 'y', 'подходит', 'ок']:
                        # Используем полученный курс
                        state['step'] = 'initial_amount'
                        self._send_message(
                            message.chat.id,
                            f"💱 Курс установлен: 1 {state['from_currency']} = {state['exchange_rate']:.6f} {state['to_currency']}\n\n"
                            "Введите начальную сумму в домашней валюте (число):"
                        )
                    elif text_lower in ['нет', 'no', 'n', 'не подходит']:
                        state['step'] = 'manual_rate'
                        self._send_message(
                            message.chat.id,
                            "Введите свой курс обмена (число):"
                        )
                    else:
                        # Пытаемся извлечь число из текста
                        custom_rate = self._extract_number_from_text(text)
                        if custom_rate is not None and custom_rate > 0:
                            state['exchange_rate'] = custom_rate
                            state['step'] = 'initial_amount'
                            self._send_message(
                                message.chat.id,
                                f"💱 Курс установлен: 1 {state['from_currency']} = {custom_rate:.6f} {state['to_currency']}\n\n"
                                "Введите начальную сумму в домашней валюте (число):"
                            )
                        else:
                            self._send_message(
                                message.chat.id,
                                "❌ Неверный формат. Введите 'да' для подтверждения или число для своего курса:"
                            )
                    return
                
                elif step == 'manual_rate':
                    custom_rate = self._extract_number_from_text(text)
                    if custom_rate is not None and custom_rate > 0:
                        state['exchange_rate'] = custom_rate
                        state['step'] = 'initial_amount'
                        self._send_message(
                            message.chat.id,
                            f"💱 Курс установлен: 1 {state['from_currency']} = {custom_rate:.6f} {state['to_currency']}\n\n"
                            "Введите начальную сумму в домашней валюте (число):"
                        )
                    else:
                        self._send_message(
                            message.chat.id,
                            "❌ Неверный формат. Введите число (например: 0.0096 или просто 0.0096):"
                        )
                    return
                
                elif step == 'initial_amount':
                    try:
                        amount = self._extract_number_from_text(text)
                        if amount is not None and amount > 0:
                            
                            # Создаем путешествие
                            user = self.db.get_user(user_id)
                            if not user:
                                user = self.db.create_user(user_id)
                            
                            trip = self.db.create_trip(
                                user.user_id,
                                state['trip_name'],
                                state['from_country'],
                                state['to_country'],
                                state['from_currency'],
                                state['to_currency'],
                                state['exchange_rate'],
                                amount
                            )
                            
                            # Очищаем состояние
                            del self.user_states[user_id]
                            
                            self._send_message(
                                message.chat.id,
                                f"✅ <b>Путешествие создано!</b>\n\n"
                                f"📍 {trip.name}\n"
                                f"Маршрут: {trip.from_country} → {trip.to_country}\n"
                                f"💱 Курс: 1 {trip.from_currency} = {trip.exchange_rate:.6f} {trip.to_currency}\n\n"
                                f"💵 Начальный баланс:\n"
                                f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                                f"• {trip.current_balance_foreign:.2f} {trip.to_currency}\n\n"
                                "Теперь просто отправьте число в чат, чтобы добавить расход!",
                                reply_markup=self._get_main_menu_keyboard()
                            )
                            logger.info(f"Пользователь {user_id} создал путешествие {trip.id}")
                        else:
                            self._send_message(
                                message.chat.id,
                                "❌ Неверный формат. Введите положительное число (например: 10000 или 10000.50):"
                            )
                    except Exception as e:
                        logger.error(f"Ошибка при создании путешествия: {e}")
                        self._send_message(message.chat.id, f"❌ Ошибка при создании путешествия: {str(e)}")
                        if user_id in self.user_states:
                            del self.user_states[user_id]
                    return
                
                elif step == 'set_rate':
                    try:
                        new_rate = self._extract_number_from_text(text)
                        if new_rate is not None and new_rate > 0:
                            trip_id = state.get('trip_id')
                            if not trip_id:
                                self._send_message(message.chat.id, "❌ Ошибка: путешествие не найдено")
                                del self.user_states[user_id]
                                return
                            
                            self.db.update_trip_exchange_rate(trip_id, new_rate)
                            trip = self.db.get_trip(trip_id)
                            
                            # Очищаем состояние
                            del self.user_states[user_id]
                            
                            self._send_message(
                                message.chat.id,
                                f"✅ <b>Курс обновлен!</b>\n\n"
                                f"💱 Новый курс: 1 {trip.from_currency} = {new_rate:.6f} {trip.to_currency}\n\n"
                                f"💰 Баланс пересчитан:\n"
                                f"• {trip.current_balance_home:.2f} {trip.from_currency}\n"
                                f"• {trip.current_balance_foreign:.2f} {trip.to_currency}",
                                reply_markup=self._get_main_menu_keyboard()
                            )
                            logger.info(f"Пользователь {user_id} обновил курс для путешествия {trip_id}")
                        else:
                            self._send_message(
                                message.chat.id,
                                "❌ Неверный формат. Введите положительное число (например: 0.526789 или просто 0.526789):"
                            )
                    except Exception as e:
                        logger.error(f"Ошибка при обновлении курса: {e}")
                        self._send_message(message.chat.id, f"❌ Ошибка: {str(e)}")
                        if user_id in self.user_states:
                            del self.user_states[user_id]
                    return
            
            # Если нет активного состояния, проверяем, является ли сообщение числом (расход)
            try:
                amount_foreign = float(text.replace(',', '.'))
                if amount_foreign <= 0:
                    return
                
                # Проверяем наличие активного путешествия
                user = self.db.get_user(user_id)
                if not user:
                    self._send_message(
                        message.chat.id,
                        "❌ Сначала используйте команду /start",
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                trip = self.db.get_active_trip(user.user_id)
                if not trip:
                    self._send_message(
                        message.chat.id,
                        "❌ У вас нет активного путешествия.\n"
                        "Создайте новое через команду /newtrip",
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                # Проверяем баланс
                if amount_foreign > trip.current_balance_foreign:
                    self._send_message(
                        message.chat.id,
                        f"❌ Недостаточно средств!\n\n"
                        f"Текущий баланс: {trip.current_balance_foreign:.2f} {trip.to_currency}\n"
                        f"Запрошено: {amount_foreign:.2f} {trip.to_currency}",
                        reply_markup=self._get_main_menu_keyboard()
                    )
                    return
                
                # Конвертируем валюту
                try:
                    amount_home = self.api_client.convert_currency(
                        amount_foreign,
                        trip.to_currency,
                        trip.from_currency
                    )
                    
                    # Показываем кнопки подтверждения
                    keyboard = types.InlineKeyboardMarkup(row_width=2)
                    keyboard.add(
                        types.InlineKeyboardButton(
                            "✅ Да",
                            callback_data=f"confirm_expense_{amount_foreign}_{trip.id}"
                        ),
                        types.InlineKeyboardButton(
                            "❌ Нет",
                            callback_data=f"cancel_expense_{amount_foreign}_{trip.id}"
                        )
                    )
                    
                    self._send_message(
                        message.chat.id,
                        f"💵 <b>Подтвердите расход:</b>\n\n"
                        f"• {amount_foreign:.2f} {trip.to_currency}\n"
                        f"• = {amount_home:.2f} {trip.from_currency}\n\n"
                        f"Добавить этот расход?",
                        reply_markup=keyboard
                    )
                except CurrencyAPIError as e:
                    self._send_message(
                        message.chat.id,
                        f"❌ Ошибка при конвертации валюты: {str(e)}",
                        reply_markup=self._get_main_menu_keyboard()
                    )
            except ValueError:
                # Сообщение не является числом, игнорируем
                pass
        
        except Exception as e:
            logger.error(f"Ошибка в handle_message: {e}")
            self._send_message(message.chat.id, "❌ Произошла ошибка. Попробуйте позже.")

