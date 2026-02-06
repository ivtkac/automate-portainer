import logging
from datetime import datetime

import urllib3

from client import PortainerClient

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


class StackDeployer:
    """
    Менеджер для розгортання стеку.
    Відповідає за ітерацію по списку серверів (VM) та запуск деплою.
    """
    def __init__(self, vms: list[dict]):
        self.vms = vms

    def deploy_to_vm(self, vm_config: dict, stacks: list[dict]) -> bool:
        """
        Виконує повний цикл деплою для конкретної машини. 
        """
        try:
            logger.info(f"[{vm_config['ip']}] VM Configuration:")
            logger.info(
                f"[{vm_config['ip']}]   Portainer: {vm_config['portainer_user']} / {vm_config['portainer_pass']}"
            )
            client = PortainerClient(
                ip=vm_config["ip"],
                username=vm_config["portainer_user"],
                password=vm_config["portainer_pass"],
            )

            if not client.authenticate():
                logger.error(
                    f"[{vm_config['ip']}] Authentication failed, aborting deployment"
                )
                return False

            endpoint_id = client.get_endpoint_id()
            if endpoint_id is None:
                logger.error(
                    f"[{vm_config['ip']}] Failed to get endpoint, aborting deployment"
                )
                return False

            success = True
            npm_deployed = False
            for stack in stacks:
                result = client.deploy_stack(
                    stack_name=stack["name"],
                    stack_content=stack["content"],
                    endpoint_id=endpoint_id,
                    env_vars=stack.get("env", {}),
                )
                success = success and result

            return success
        except Exception as e:
            logger.error(f"[{vm_config['ip']}] Deployment failed: {str(e)}")
            return False

    def deploy_all(self, stacks: list[dict]):
        logger.info(f"Starting deployment to {len(self.vms)} VM(s)...")

        results = {}
        for vm in self.vms:
            logger.info(f"\n{'=' * 60}")
            logger.info(f"Deploying to VM: {vm['ip']}")
            logger.info(f"{'=' * 60}")

            results[vm["ip"]] = self.deploy_to_vm(vm, stacks)

        logger.info(f"\n{'=' * 60}")
        logger.info("DEPLOYMENT SUMMARY")
        logger.info(f"{'=' * 60}")
        for ip, success in results.items():
            status = "SUCCESS" if success else "FAILED"
            logger.info(f"{ip}: {status}")
