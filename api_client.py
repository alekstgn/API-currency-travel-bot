"""
Модуль для работы с API exchangerate.host.
Содержит класс CurrencyAPIClient для получения курсов валют и конвертации.
"""
import requests
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class CurrencyAPIError(Exception):
    """Исключение для ошибок API валют."""
    pass


class CurrencyAPIClient:
    """Класс для работы с API exchangerate.host."""
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Инициализация клиента API.
        
        Args:
            api_key: API ключ от exchangerate.host (опционально, для бесплатного API не требуется)
        """
        self.api_key = api_key
        self.base_url = "https://api.exchangerate.host"
        logger.info("Инициализирован клиент API exchangerate.host")
    
    def get_exchange_rate(self, from_currency: str, to_currency: str) -> float:
        """
        Получает курс обмена между двумя валютами.
        
        Args:
            from_currency: Исходная валюта (3 символа)
            to_currency: Целевая валюта (3 символа)
            
        Returns:
            float: Курс обмена (сколько to_currency за 1 from_currency)
            
        Raises:
            CurrencyAPIError: При ошибке API или сети
        """
        try:
            # Используем бесплатный endpoint exchangerate.host
            # Формат: /convert?from=USD&to=EUR&amount=1
            url = f"{self.base_url}/convert"
            params = {
                'from': from_currency.upper(),
                'to': to_currency.upper(),
                'amount': 1
            }
            
            # Добавляем ключ только если он указан (для платных планов)
            if self.api_key:
                params['access_key'] = self.api_key
            
            logger.info(f"Запрос курса обмена: {from_currency} -> {to_currency}")
            response = requests.get(url, params=params, timeout=10)
            
            # Проверяем статус ответа
            if response.status_code == 401:
                # Если 401, пробуем без ключа (бесплатный API)
                if self.api_key:
                    logger.warning("Получена ошибка 401, пробуем без API ключа")
                    params.pop('access_key', None)
                    response = requests.get(url, params=params, timeout=10)
            
            response.raise_for_status()
            data = response.json()
            
            # exchangerate.host возвращает результат в разных форматах
            # Проверяем все возможные варианты
            rate = None
            
            if isinstance(data, dict):
                if 'result' in data:
                    rate = float(data['result'])
                elif 'info' in data and isinstance(data['info'], dict) and 'rate' in data['info']:
                    rate = float(data['info']['rate'])
                elif 'query' in data and 'result' in data['query']:
                    rate = float(data['query']['result'])
                elif 'success' in data and data.get('success') and 'result' in data:
                    rate = float(data['result'])
            elif isinstance(data, (int, float)):
                rate = float(data)
            
            if rate is None:
                # Если не удалось получить курс, пробуем через latest endpoint
                logger.info("Пробуем получить курс через /latest endpoint")
                latest_url = f"{self.base_url}/latest"
                latest_params = {'base': from_currency.upper()}
                latest_response = requests.get(latest_url, params=latest_params, timeout=10)
                latest_response.raise_for_status()
                latest_data = latest_response.json()
                
                if 'rates' in latest_data and to_currency.upper() in latest_data['rates']:
                    rate = float(latest_data['rates'][to_currency.upper()])
                else:
                    raise CurrencyAPIError(f"Не удалось получить курс обмена. Ответ API: {data}")
            
            logger.info(f"Получен курс обмена: 1 {from_currency} = {rate} {to_currency}")
            return rate
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Сетевая ошибка при запросе курса обмена: {e}")
            raise CurrencyAPIError(f"Сетевая ошибка: {str(e)}")
        except (ValueError, KeyError, TypeError) as e:
            logger.error(f"Ошибка при обработке ответа API: {e}, ответ: {data if 'data' in locals() else 'N/A'}")
            raise CurrencyAPIError(f"Ошибка обработки ответа: {str(e)}")
    
    def convert_currency(
        self,
        amount: float,
        from_currency: str,
        to_currency: str
    ) -> float:
        """
        Конвертирует сумму из одной валюты в другую.
        
        Args:
            amount: Сумма для конвертации
            from_currency: Исходная валюта (3 символа)
            to_currency: Целевая валюта (3 символа)
            
        Returns:
            float: Конвертированная сумма
            
        Raises:
            CurrencyAPIError: При ошибке API или сети
        """
        try:
            # Используем бесплатный endpoint exchangerate.host
            url = f"{self.base_url}/convert"
            params = {
                'from': from_currency.upper(),
                'to': to_currency.upper(),
                'amount': amount
            }
            
            # Добавляем ключ только если он указан (для платных планов)
            if self.api_key:
                params['access_key'] = self.api_key
            
            logger.info(f"Конвертация {amount} {from_currency} -> {to_currency}")
            response = requests.get(url, params=params, timeout=10)
            
            # Проверяем статус ответа
            if response.status_code == 401:
                # Если 401, пробуем без ключа (бесплатный API)
                if self.api_key:
                    logger.warning("Получена ошибка 401, пробуем без API ключа")
                    params.pop('access_key', None)
                    response = requests.get(url, params=params, timeout=10)
            
            response.raise_for_status()
            data = response.json()
            
            # exchangerate.host возвращает результат в разных форматах
            converted_amount = None
            
            if isinstance(data, dict):
                if 'result' in data:
                    converted_amount = float(data['result'])
                elif 'info' in data and isinstance(data['info'], dict) and 'rate' in data['info']:
                    rate = float(data['info']['rate'])
                    converted_amount = amount * rate
                elif 'query' in data and 'result' in data['query']:
                    converted_amount = float(data['query']['result'])
                elif 'success' in data and data.get('success') and 'result' in data:
                    converted_amount = float(data['result'])
            elif isinstance(data, (int, float)):
                converted_amount = float(data)
            
            if converted_amount is None:
                # Если не удалось получить результат, используем курс и вычисляем вручную
                logger.info("Вычисляем конвертацию через курс обмена")
                rate = self.get_exchange_rate(from_currency, to_currency)
                converted_amount = amount * rate
            
            logger.info(f"Конвертировано: {amount} {from_currency} = {converted_amount} {to_currency}")
            return converted_amount
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Сетевая ошибка при конвертации валюты: {e}")
            raise CurrencyAPIError(f"Сетевая ошибка: {str(e)}")
        except (ValueError, KeyError, TypeError) as e:
            logger.error(f"Ошибка при обработке ответа API: {e}, ответ: {data if 'data' in locals() else 'N/A'}")
            raise CurrencyAPIError(f"Ошибка обработки ответа: {str(e)}")

