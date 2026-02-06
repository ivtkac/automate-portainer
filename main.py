import os

import dotenv

from deployer import StackDeployer
from templates import StackTemplates

dotenv.load_dotenv()


vms = [
    {
        "ip": os.getenv("IP"),
        "portainer_user": os.getenv("PORTAINER_USER"),
        "portainer_pass": os.getenv("PORTAINER_PASS"),
    },
]

stacks = [
    {
        "name": "npm",
        "content": StackTemplates.NPM,
        "env": {
            "INTIIAL_ADMIN_EMAIL": os.getenv("INITIAL_ADMIN_EMAIL", "admin@mail.com"),
            "INITIAL_ADMIN_PASSWORD": os.getenv("INITIAL_ADMIN_PASSWORD"),
        },
    },
    {
        "name": "wg-easy",
        "content": StackTemplates.WIREGUARD,
        "env": {
            "WG_ADMIN_USER": os.getenv("WG_ADMIN_USER"),
            "WG_ADMIN_PASS": os.getenv("WG_ADMIN_PASS"),
            "WG_HOST": os.getenv("WG_HOST"),
            "WG_PORT": str(os.getenv("WG_PORT", "51820")),
        },
    },
]

deployer = StackDeployer(vms)
deployer.deploy_all(stacks)
