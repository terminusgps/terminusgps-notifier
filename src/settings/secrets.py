import json
import logging
import os

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def get_secret(
    secret_id: str, region_name: str = "us-east-1"
) -> dict[str, str]:
    client = boto3.session.Session().client(
        service_name="secretsmanager", region_name=region_name
    )

    try:
        response = client.get_secret_value(SecretId=secret_id)
    except ClientError as error:
        logger.exception(error)
        return {}
    else:
        return json.loads(response["SecretString"])


def main():
    secret = get_secret("terminusgps-notifier/prod")
    for k, v in secret.items():
        os.environ.setdefault(k, v)


if __name__ == "__main__":
    main()
