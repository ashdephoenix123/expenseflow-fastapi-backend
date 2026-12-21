from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit
import hashlib
import logging
import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import HTTPException


@dataclass(frozen=True)
class EmailLinkConfig:
    base_url: str
    sender: str
    region: str

    def link(self, token: str) -> str:
        # Fragments stay in the browser and are not sent to HTTP access logs.
        return self.base_url + "#" + urlencode({"token": token})


def email_link_config(env_key: str) -> EmailLinkConfig:
    base_url = os.getenv(env_key, "")
    sender = os.getenv("SES_FROM_EMAIL")
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")
    try:
        url = urlsplit(base_url)
        local_http = url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
        valid_url = (
            (url.scheme == "https" or local_http) and url.hostname and url.username is None
            and url.password is None and not url.query and not url.fragment
            and "\\" not in base_url
            and not any(char.isspace() for char in base_url)
        )
        # Accessing port also validates malformed port numbers.
        url.port
    except ValueError:
        valid_url = False
    if not sender or not region or not valid_url:
        raise HTTPException(503, "Email delivery is not configured")
    return EmailLinkConfig(base_url, sender, region)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def send_email(email: str, subject: str, message: str, config: EmailLinkConfig) -> str:
    client = boto3.client("ses", region_name=config.region, config=Config(
        connect_timeout=3, read_timeout=5, retries={"total_max_attempts": 1},
    ))
    response = client.send_email(
        Source=config.sender,
        Destination={"ToAddresses": [email]},
        Message={
            "Subject": {"Data": subject},
            "Body": {"Text": {"Data": message}},
        },
    )
    return response["MessageId"]


def log_delivery_failure(logger: logging.Logger, operation: str, exc: Exception,
                         email: str, config: EmailLinkConfig) -> None:
    if isinstance(exc, ClientError):
        error = exc.response.get("Error", {})
        message = error.get("Message", "").lower()
        reason = "Check the SES sending status in this region"
        if "not verified" in message:
            identities = {item.strip() for item in message.partition(":")[2].split(",")}
            roles = [role for role, address in (("sender", config.sender), ("recipient", email))
                     if address.lower() in identities]
            reason = "Unverified SES identity: " + (" and ".join(roles) or "check sender and recipient")
        logger.error("%s delivery failed (%s, region=%s, request_id=%s). %s",
                     operation, error.get("Code"), config.region,
                     exc.response.get("ResponseMetadata", {}).get("RequestId"), reason)
    else:
        # Provider exceptions can contain addresses and tokens. Do not log their contents.
        logger.error("%s delivery failed (%s)", operation, type(exc).__name__)
