import logging
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(
            f"deployment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class PortainerClient:
    """
    Клієнт для взаємодії з API Portainer.

    Підтримує автентифікацію через JWT, пошук ID endpoints та розгортання Stack (Docker Compose)
    """

    def __init__(self, ip: str, username: str, password: str, port: int = 9443):
        """
        Ініціалізація клієнта.
        :param ip: IP-адреса сервера Portainer
        :param username: Логін Portainer
        :param password: Пароль Portainer
        :param port: Порт (за замовчуванням 9443 для HTTPS)
        """
        self.ip = ip
        self.base_url = f"https://{ip}:{port}/api"
        self.origin_url = f"https://{ip}:{port}"
        self.username = username
        self.password = password
        self.jwt_token: str | None = None

    def _make_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}{endpoint}"

        headers = kwargs.pop("headers", {})
        headers["Content-Type"] = "application/json"

        if self.jwt_token:
            headers["Authorization"] = f"Bearer {self.jwt_token}"

        kwargs["verify"] = False
        kwargs["headers"] = headers

        response = requests.request(method, url, **kwargs)
        return response

    def authenticate(self) -> bool:
        """
        Виконує вхід у Portainer та отримує JWT токен.
        :return: True, якщо автентфікація успішна.
        """
        try:
            logger.info(f"[{self.ip}] Authenticating...")

            response = requests.post(
                f"{self.base_url}/auth",
                json={"username": self.username, "password": self.password},
                verify=False,
                timeout=10,
            )
            response.raise_for_status()

            self.jwt_token = response.json().get("jwt")
            if not self.jwt_token:
                logger.error(f"[{self.ip}] No JWT token in response")
                return False

            logger.info(f"[{self.ip}] Authenticated successfully")
            return True

        except requests.exceptions.HTTPError as e:
            logger.error(
                f"[{self.ip}] Authentication failed: {e.response.status_code} - {e.response.text}"
            )
            return False
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.ip}] Network error during authentication: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"[{self.ip}] Authentication error: {str(e)}")
            return False

    def get_endpoint_id(self, endpoint_name: str = "local") -> int | None:
        if not self.jwt_token:
            logger.error(f"[{self.ip}] Not authenticated")
            return None

        try:
            logger.info(f"[{self.ip}] Fetching endpoints...")

            response = self._make_request("GET", "/endpoints", timeout=10)
            response.raise_for_status()

            endpoints = response.json()
            endpoint = next(
                (e for e in endpoints if e["Name"] == endpoint_name),
                endpoints[0] if endpoints else None,
            )

            if endpoint:
                endpoint_id = endpoint["Id"]
                logger.info(f"[{self.ip}] Using Endpoint ID: {endpoint_id}")
                return endpoint_id
            else:
                raise Exception("No endpoints found")
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.ip}] Failed to get endpoint: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"[{self.ip}] Failed to get endpoint: {str(e)}")
            raise

    def deploy_stack(
        self,
        stack_name: str,
        stack_content: str,
        endpoint_id: int,
        env_vars: dict[str, str] | None = None,
    ) -> bool:
        """
        Розгортає новий стек на вказаному ендпоінті.
        
        :param stack_name: Назва стеку у Portainer
        :param stack_content: Docker Compose текст
        :param endpoint_id: ID середовища (напр. 1 для local)
        :param env_vars: Словник змінних оточення {КЛЮЧ: ЗНАЧЕННЯ}
        """
        if not self.jwt_token:
            logger.error(f"[{self.ip}] Not authenticated")
            return False

        try:
            logger.info(f"[{self.ip}] Deploying stack '{stack_name}'....")

            env_list = [{"name": k, "value": v} for k, v in (env_vars or {}).items()]

            stack_data = {
                "name": stack_name,
                "StackFileContent": stack_content,
                "env": env_list,
            }

            response = self._make_request(
                "POST",
                f"/stacks/create/standalone/string?endpointId={endpoint_id}",
                json=stack_data,
                timeout=30,
            )

            if response.status_code in [200, 201]:
                logger.info(f"[{self.ip}] Stack '{stack_name}' deployed successfully")
                return True
            elif response.status_code == 409:
                logger.warning(f"[{self.ip}] Stack '{stack_name}' already exists")
                return True
            else:
                logger.error(
                    f"[{self.ip}] Stack '{stack_name}' deployment failed ({response.status_code}): {response.text}"
                )
                return False
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.ip}] Stack deployment network error: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"[{self.ip}] Stack deployment error: {str(e)}")
            return False
