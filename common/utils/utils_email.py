import boto3
import logging

from typing import List, Optional
from botocore.exceptions import ClientError

from .config_settings import get_settings


logger = logging.getLogger(__name__)


def normalize_email(email: str) -> str:
    """
    Normalize email address by converting to lowercase
    
    Args:
        email: Email address to normalize
        
    Returns:
        Normalized email address
    """
    if not email:
        return ""
    return email.strip().lower()


def send_email(recipients: List[str], subject: str, body_text: str, body_html: Optional[str] = None) -> bool:
    settings = get_settings()
    ses_client = boto3.client('ses', region_name='us-east-1')
    CHARSET = "UTF-8"
    try:
        response = ses_client.send_email(
            Destination={'ToAddresses': [normalize_email(email) for email in recipients]},
            Message={
                'Body': {
                    'Text': {'Charset': CHARSET, 'Data': body_text},
                    # Optional HTML body
                    **({'Html': {'Charset': CHARSET, 'Data': body_html}} if body_html else {})
                },
                'Subject': {'Charset': CHARSET, 'Data': subject}
            },
            Source=settings.DEFAULT_EMAIL_SENDER
        )
    except ClientError as e:
        logger.error(f"Error sending email: {e.response['Error']['Message']}")
        return False
    else:
        logger.info(f"Email sent! Message ID: {response['MessageId']}")
        return True
