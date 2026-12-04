import json
import logging
import os

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def get_client():
    session = boto3.session.Session()
    return session.client(
        service_name="secretsmanager", region_name="us-east-1"
    )


def get_secret(secret_id: str):
    client = get_client()
    try:
        response = client.get_secret_value(SecretId=secret_id)
    except ClientError as e:
        logger.exception(e)
        return {}
    else:
        return json.loads(response["SecretString"])


def main():
    secret = get_secret("terminusgps-notifier/prod")
    for k, v in secret.items():
        os.environ.setdefault(k, v)


if __name__ == "__main__":
    main()
