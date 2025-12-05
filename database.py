"""
Модуль для работы с базой данных SQLite.
Содержит класс Database с методами для работы с пользователями, путешествиями и расходами.
"""
import sqlite3
import logging
from typing import Optional, List
from models import User, Trip, Expense

logger = logging.getLogger(__name__)


class Database:
    """Класс для работы с базой данных SQLite."""
    
    def __init__(self, db_name: str = 'travel.db'):
        """
        Инициализация подключения к базе данных.
        
        Args:
            db_name: Имя файла базы данных
        """
        self.db_name = db_name
        try:
            self.conn = sqlite3.connect(db_name, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.cursor = self.conn.cursor()
            self._create_tables()
            logger.info(f"Подключение к базе данных {db_name} установлено")
        except sqlite3.Error as e:
            logger.error(f"Ошибка при подключении к базе данных: {e}")
            raise
    
    def _create_tables(self):
        """Создает таблицы в базе данных, если их еще нет."""
        try:
            # Таблица пользователей
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            
            # Таблица путешествий
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS trips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    from_country TEXT NOT NULL,
                    to_country TEXT NOT NULL,
                    from_currency TEXT NOT NULL,
                    to_currency TEXT NOT NULL,
                    exchange_rate REAL NOT NULL,
                    initial_amount_home REAL NOT NULL,
                    current_balance_home REAL NOT NULL,
                    current_balance_foreign REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    is_active INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)
            
            # Таблица расходов
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id INTEGER NOT NULL,
                    amount_foreign REAL NOT NULL,
                    amount_home REAL NOT NULL,
                    description TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (trip_id) REFERENCES trips(id)
                )
            """)
            
            self.conn.commit()
            logger.info("Таблицы базы данных созданы или уже существуют")
        except sqlite3.Error as e:
            logger.error(f"Ошибка при создании таблиц: {e}")
            raise
    
    # Методы для работы с пользователями
    
    def create_user(self, telegram_id: int) -> User:
        """
        Создает нового пользователя.
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            User: Созданный пользователь
        """
        try:
            from datetime import datetime
            created_at = datetime.now().isoformat()
            self.cursor.execute(
                "INSERT INTO users (telegram_id, created_at) VALUES (?, ?)",
                (telegram_id, created_at)
            )
            self.conn.commit()
            user_id = self.cursor.lastrowid
            logger.info(f"Создан пользователь с telegram_id={telegram_id}, user_id={user_id}")
            return User(user_id, telegram_id, created_at)
        except sqlite3.IntegrityError:
            logger.warning(f"Пользователь с telegram_id={telegram_id} уже существует")
            return self.get_user(telegram_id)
        except sqlite3.Error as e:
            logger.error(f"Ошибка при создании пользователя: {e}")
            raise
    
    def get_user(self, telegram_id: int) -> Optional[User]:
        """
        Получает пользователя по Telegram ID.
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            User или None, если пользователь не найден
        """
        try:
            self.cursor.execute(
                "SELECT * FROM users WHERE telegram_id = ?",
                (telegram_id,)
            )
            row = self.cursor.fetchone()
            if row:
                return User(row['user_id'], row['telegram_id'], row['created_at'])
            return None
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении пользователя: {e}")
            raise
    
    def user_exists(self, telegram_id: int) -> bool:
        """
        Проверяет существование пользователя.
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            bool: True, если пользователь существует
        """
        return self.get_user(telegram_id) is not None
    
    # Методы для работы с путешествиями
    
    def create_trip(
        self,
        user_id: int,
        name: str,
        from_country: str,
        to_country: str,
        from_currency: str,
        to_currency: str,
        exchange_rate: float,
        initial_amount_home: float
    ) -> Trip:
        """
        Создает новое путешествие.
        
        Args:
            user_id: ID пользователя
            name: Название путешествия
            from_country: Страна отправления
            to_country: Страна назначения
            from_currency: Валюта отправления
            to_currency: Валюта назначения
            exchange_rate: Курс обмена
            initial_amount_home: Начальная сумма в домашней валюте
            
        Returns:
            Trip: Созданное путешествие
        """
        try:
            from datetime import datetime
            created_at = datetime.now().isoformat()
            current_balance_home = initial_amount_home
            current_balance_foreign = initial_amount_home * exchange_rate
            
            # Деактивируем все предыдущие путешествия пользователя
            self.cursor.execute(
                "UPDATE trips SET is_active = 0 WHERE user_id = ?",
                (user_id,)
            )
            
            self.cursor.execute("""
                INSERT INTO trips (
                    user_id, name, from_country, to_country,
                    from_currency, to_currency, exchange_rate,
                    initial_amount_home, current_balance_home,
                    current_balance_foreign, created_at, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (
                user_id, name, from_country, to_country,
                from_currency, to_currency, exchange_rate,
                initial_amount_home, current_balance_home,
                current_balance_foreign, created_at
            ))
            self.conn.commit()
            trip_id = self.cursor.lastrowid
            logger.info(f"Создано путешествие id={trip_id} для пользователя user_id={user_id}")
            
            return Trip(
                trip_id, user_id, name, from_country, to_country,
                from_currency, to_currency, exchange_rate,
                initial_amount_home, current_balance_home,
                current_balance_foreign, created_at, True
            )
        except sqlite3.Error as e:
            logger.error(f"Ошибка при создании путешествия: {e}")
            raise
    
    def get_trip(self, trip_id: int) -> Optional[Trip]:
        """
        Получает путешествие по ID.
        
        Args:
            trip_id: ID путешествия
            
        Returns:
            Trip или None, если путешествие не найдено
        """
        try:
            self.cursor.execute("SELECT * FROM trips WHERE id = ?", (trip_id,))
            row = self.cursor.fetchone()
            if row:
                return self._row_to_trip(row)
            return None
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении путешествия: {e}")
            raise
    
    def get_user_trips(self, user_id: int) -> List[Trip]:
        """
        Получает все путешествия пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            List[Trip]: Список путешествий
        """
        try:
            self.cursor.execute(
                "SELECT * FROM trips WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,)
            )
            rows = self.cursor.fetchall()
            return [self._row_to_trip(row) for row in rows]
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении путешествий пользователя: {e}")
            raise
    
    def get_active_trip(self, user_id: int) -> Optional[Trip]:
        """
        Получает активное путешествие пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Trip или None, если активное путешествие не найдено
        """
        try:
            self.cursor.execute(
                "SELECT * FROM trips WHERE user_id = ? AND is_active = 1",
                (user_id,)
            )
            row = self.cursor.fetchone()
            if row:
                return self._row_to_trip(row)
            return None
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении активного путешествия: {e}")
            raise
    
    def set_active_trip(self, user_id: int, trip_id: int) -> None:
        """
        Устанавливает путешествие как активное.
        
        Args:
            user_id: ID пользователя
            trip_id: ID путешествия
        """
        try:
            # Деактивируем все путешествия пользователя
            self.cursor.execute(
                "UPDATE trips SET is_active = 0 WHERE user_id = ?",
                (user_id,)
            )
            # Активируем выбранное путешествие
            self.cursor.execute(
                "UPDATE trips SET is_active = 1 WHERE id = ? AND user_id = ?",
                (trip_id, user_id)
            )
            self.conn.commit()
            logger.info(f"Путешествие id={trip_id} установлено как активное для user_id={user_id}")
        except sqlite3.Error as e:
            logger.error(f"Ошибка при установке активного путешествия: {e}")
            raise
    
    def update_trip_balance(
        self,
        trip_id: int,
        new_balance_home: float,
        new_balance_foreign: float
    ) -> None:
        """
        Обновляет баланс путешествия.
        
        Args:
            trip_id: ID путешествия
            new_balance_home: Новый баланс в домашней валюте
            new_balance_foreign: Новый баланс в валюте пребывания
        """
        try:
            self.cursor.execute("""
                UPDATE trips
                SET current_balance_home = ?, current_balance_foreign = ?
                WHERE id = ?
            """, (new_balance_home, new_balance_foreign, trip_id))
            self.conn.commit()
            logger.info(f"Баланс путешествия id={trip_id} обновлен")
        except sqlite3.Error as e:
            logger.error(f"Ошибка при обновлении баланса: {e}")
            raise
    
    def update_trip_exchange_rate(self, trip_id: int, new_rate: float) -> None:
        """
        Обновляет курс обмена путешествия и пересчитывает балансы.
        
        Args:
            trip_id: ID путешествия
            new_rate: Новый курс обмена
        """
        try:
            trip = self.get_trip(trip_id)
            if not trip:
                raise ValueError(f"Путешествие с id={trip_id} не найдено")
            
            # Пересчитываем баланс в валюте пребывания на основе нового курса
            new_balance_foreign = trip.current_balance_home * new_rate
            
            self.cursor.execute("""
                UPDATE trips
                SET exchange_rate = ?, current_balance_foreign = ?
                WHERE id = ?
            """, (new_rate, new_balance_foreign, trip_id))
            self.conn.commit()
            logger.info(f"Курс обмена путешествия id={trip_id} обновлен на {new_rate}")
        except sqlite3.Error as e:
            logger.error(f"Ошибка при обновлении курса: {e}")
            raise
    
    def _row_to_trip(self, row: sqlite3.Row) -> Trip:
        """Преобразует строку из БД в объект Trip."""
        return Trip(
            row['id'],
            row['user_id'],
            row['name'],
            row['from_country'],
            row['to_country'],
            row['from_currency'],
            row['to_currency'],
            row['exchange_rate'],
            row['initial_amount_home'],
            row['current_balance_home'],
            row['current_balance_foreign'],
            row['created_at'],
            bool(row['is_active'])
        )
    
    # Методы для работы с расходами
    
    def add_expense(
        self,
        trip_id: int,
        amount_foreign: float,
        amount_home: float,
        description: Optional[str] = None
    ) -> Expense:
        """
        Добавляет расход в путешествие.
        
        Args:
            trip_id: ID путешествия
            amount_foreign: Сумма в валюте пребывания
            amount_home: Сумма в домашней валюте
            description: Описание расхода
            
        Returns:
            Expense: Созданный расход
        """
        try:
            from datetime import datetime
            created_at = datetime.now().isoformat()
            
            self.cursor.execute("""
                INSERT INTO expenses (trip_id, amount_foreign, amount_home, description, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (trip_id, amount_foreign, amount_home, description, created_at))
            
            # Обновляем баланс путешествия
            trip = self.get_trip(trip_id)
            if trip:
                new_balance_foreign = trip.current_balance_foreign - amount_foreign
                new_balance_home = new_balance_foreign / trip.exchange_rate
                self.update_trip_balance(trip_id, new_balance_home, new_balance_foreign)
            
            self.conn.commit()
            expense_id = self.cursor.lastrowid
            logger.info(f"Добавлен расход id={expense_id} для путешествия id={trip_id}")
            
            return Expense(expense_id, trip_id, amount_foreign, amount_home, description, created_at)
        except sqlite3.Error as e:
            logger.error(f"Ошибка при добавлении расхода: {e}")
            raise
    
    def get_trip_expenses(self, trip_id: int) -> List[Expense]:
        """
        Получает все расходы путешествия.
        
        Args:
            trip_id: ID путешествия
            
        Returns:
            List[Expense]: Список расходов
        """
        try:
            self.cursor.execute(
                "SELECT * FROM expenses WHERE trip_id = ? ORDER BY created_at DESC",
                (trip_id,)
            )
            rows = self.cursor.fetchall()
            return [
                Expense(
                    row['id'],
                    row['trip_id'],
                    row['amount_foreign'],
                    row['amount_home'],
                    row['description'],
                    row['created_at']
                )
                for row in rows
            ]
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении расходов: {e}")
            raise
    
    def get_total_expenses(self, trip_id: int) -> float:
        """
        Получает общую сумму расходов путешествия в валюте пребывания.
        
        Args:
            trip_id: ID путешествия
            
        Returns:
            float: Общая сумма расходов
        """
        try:
            self.cursor.execute(
                "SELECT SUM(amount_foreign) as total FROM expenses WHERE trip_id = ?",
                (trip_id,)
            )
            row = self.cursor.fetchone()
            return row['total'] or 0.0
        except sqlite3.Error as e:
            logger.error(f"Ошибка при получении общей суммы расходов: {e}")
            raise

