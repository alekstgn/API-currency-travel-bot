"""
Модуль с классами данных для приложения.
Содержит модели User, Trip и Expense.
"""
from datetime import datetime
from typing import Optional


class User:
    """Класс для представления пользователя."""
    
    def __init__(self, user_id: int, telegram_id: int, created_at: Optional[str] = None):
        """
        Инициализация пользователя.
        
        Args:
            user_id: ID пользователя в базе данных
            telegram_id: Telegram ID пользователя
            created_at: Дата создания (timestamp или строка)
        """
        self.user_id = user_id
        self.telegram_id = telegram_id
        self.created_at = created_at or datetime.now().isoformat()
    
    def __repr__(self) -> str:
        """Строковое представление пользователя."""
        return f"User(user_id={self.user_id}, telegram_id={self.telegram_id}, created_at={self.created_at})"


class Trip:
    """Класс для представления путешествия."""
    
    def __init__(
        self,
        id: int,
        user_id: int,
        name: str,
        from_country: str,
        to_country: str,
        from_currency: str,
        to_currency: str,
        exchange_rate: float,
        initial_amount_home: float,
        current_balance_home: float,
        current_balance_foreign: float,
        created_at: Optional[str] = None,
        is_active: bool = False
    ):
        """
        Инициализация путешествия.
        
        Args:
            id: ID путешествия
            user_id: ID пользователя
            name: Название путешествия
            from_country: Страна отправления
            to_country: Страна назначения
            from_currency: Валюта отправления (3 символа)
            to_currency: Валюта назначения (3 символа)
            exchange_rate: Курс обмена
            initial_amount_home: Начальная сумма в домашней валюте
            current_balance_home: Текущий баланс в домашней валюте
            current_balance_foreign: Текущий баланс в валюте пребывания
            created_at: Дата создания
            is_active: Активно ли путешествие
        """
        # Валидация валют
        if len(from_currency) != 3 or not from_currency.isalpha():
            raise ValueError(f"Неверный формат валюты отправления: {from_currency}")
        if len(to_currency) != 3 or not to_currency.isalpha():
            raise ValueError(f"Неверный формат валюты назначения: {to_currency}")
        
        # Валидация курса и сумм
        if exchange_rate <= 0:
            raise ValueError(f"Курс обмена должен быть положительным: {exchange_rate}")
        if initial_amount_home < 0:
            raise ValueError(f"Начальная сумма не может быть отрицательной: {initial_amount_home}")
        
        self.id = id
        self.user_id = user_id
        self.name = name
        self.from_country = from_country
        self.to_country = to_country
        self.from_currency = from_currency.upper()
        self.to_currency = to_currency.upper()
        self.exchange_rate = exchange_rate
        self.initial_amount_home = initial_amount_home
        self.current_balance_home = current_balance_home
        self.current_balance_foreign = current_balance_foreign
        self.created_at = created_at or datetime.now().isoformat()
        self.is_active = is_active
    
    def calculate_balance(self) -> tuple[float, float]:
        """
        Пересчитывает баланс в зависимости от курса.
        
        Returns:
            tuple: (баланс в домашней валюте, баланс в валюте пребывания)
        """
        # Если есть баланс в домашней валюте, пересчитываем в валюту пребывания
        if self.current_balance_home > 0:
            self.current_balance_foreign = self.current_balance_home * self.exchange_rate
        # Если есть баланс в валюте пребывания, пересчитываем в домашнюю
        elif self.current_balance_foreign > 0:
            self.current_balance_home = self.current_balance_foreign / self.exchange_rate
        
        return self.current_balance_home, self.current_balance_foreign
    
    def add_expense(self, amount_foreign: float) -> None:
        """
        Добавляет расход в валюте пребывания и обновляет балансы.
        
        Args:
            amount_foreign: Сумма расхода в валюте пребывания
        """
        if amount_foreign < 0:
            raise ValueError(f"Сумма расхода не может быть отрицательной: {amount_foreign}")
        
        if amount_foreign > self.current_balance_foreign:
            raise ValueError(f"Недостаточно средств. Баланс: {self.current_balance_foreign}, запрошено: {amount_foreign}")
        
        self.current_balance_foreign -= amount_foreign
        self.current_balance_home = self.current_balance_foreign / self.exchange_rate
    
    def __repr__(self) -> str:
        """Строковое представление путешествия."""
        return (f"Trip(id={self.id}, name='{self.name}', "
                f"from={self.from_country} ({self.from_currency}), "
                f"to={self.to_country} ({self.to_currency}), "
                f"rate={self.exchange_rate}, "
                f"balance={self.current_balance_home} {self.from_currency} / "
                f"{self.current_balance_foreign} {self.to_currency})")


class Expense:
    """Класс для представления расхода."""
    
    def __init__(
        self,
        id: int,
        trip_id: int,
        amount_foreign: float,
        amount_home: float,
        description: Optional[str] = None,
        created_at: Optional[str] = None
    ):
        """
        Инициализация расхода.
        
        Args:
            id: ID расхода
            trip_id: ID путешествия
            amount_foreign: Сумма в валюте пребывания
            amount_home: Сумма в домашней валюте (конвертированная)
            description: Описание расхода
            created_at: Дата создания
        """
        if amount_foreign < 0:
            raise ValueError(f"Сумма расхода не может быть отрицательной: {amount_foreign}")
        if amount_home < 0:
            raise ValueError(f"Конвертированная сумма не может быть отрицательной: {amount_home}")
        
        self.id = id
        self.trip_id = trip_id
        self.amount_foreign = amount_foreign
        self.amount_home = amount_home
        self.description = description
        self.created_at = created_at or datetime.now().isoformat()
    
    def __repr__(self) -> str:
        """Строковое представление расхода."""
        desc = f", description='{self.description}'" if self.description else ""
        return (f"Expense(id={self.id}, trip_id={self.trip_id}, "
                f"amount_foreign={self.amount_foreign}, "
                f"amount_home={self.amount_home}{desc})")

