import time
import requests


class BaseApi:

    def __init__(self, base_url: str, timeout: int, retry_count: int):
        self.base_url = base_url
        self.timeout = timeout
        self.retry_count = retry_count

    def _request(self, method: str, path: str, **kwargs):
        url = f"{self.base_url}{path}"
        last_error = None

        for attempt in range(self.retry_count):
            try:
                response = requests.request(
                    method=method,
                    url=url,
                    timeout=self.timeout,
                    **kwargs
                )

                if 400 <= response.status_code < 500:
                    return response

                if response.status_code >= 500:
                    last_error = f"Сервер повернув {response.status_code}"
                    print(f"Спроба {attempt + 1}/{self.retry_count} невдала: {last_error}")
                    time.sleep(1)
                    continue

                return response

            except requests.exceptions.Timeout:
                last_error = f"Timeout після {self.timeout} секунд"
                print(f"Спроба {attempt + 1}/{self.retry_count} невдала: {last_error}")
                time.sleep(1)

            except requests.exceptions.ConnectionError:
                last_error = "Не вдалось підключитись до сервера"
                print(f"Спроба {attempt + 1}/{self.retry_count} невдала: {last_error}")
                time.sleep(1)

        raise Exception(f"Всі {self.retry_count} спроби невдалі. Остання помилка: {last_error}")