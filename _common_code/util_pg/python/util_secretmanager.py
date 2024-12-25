import os
import boto3
import urllib3
import json

from botocore.exceptions import ClientError
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



class SecretsManager:
    def __init__(self):
        self.http = urllib3.PoolManager()
        self.is_lambda = bool(os.environ.get('AWS_LAMBDA_FUNCTION_NAME'))
        self.port = os.environ.get('PARAMETERS_SECRETS_EXTENSION_HTTP_PORT', '2773')
        self.session = boto3.session.Session()

    def get_secret(self, secret_arn):
        """
        Attempts to get secret first from Lambda extension cache,
        falls back to direct Secrets Manager call if extension is unavailable
        """
        try:
            if self.is_lambda:
                try:
                    return self._get_secret_from_extension(secret_arn)
                except Exception as e:
                    logger.warning(f"Failed to get secret from extension: {e}. Falling back to direct API call.")
                    return self._get_secret_from_api(secret_arn)
            else:
                return self._get_secret_from_api(secret_arn)
        except Exception as e:
            logger.error(f"Failed to retrieve secret: {e}")
            raise

    def _get_secret_from_extension(self, secret_arn):
        """Retrieve secret from Lambda extension"""
        base_url = f"http://127.0.0.1:{self.port}"
        url = f"{base_url}/secretsmanager/get?secretId={secret_arn}"
        
        headers = {
            "X-Aws-Parameters-Secrets-Token": os.environ.get('AWS_SESSION_TOKEN', ''),
            "Content-Type": "application/json"
        }

        logger.info(f"Attempting to retrieve secret from extension at: {url}")
        
        try:
            response = self.http.request(
                "GET",
                url,
                headers=headers,
                timeout=urllib3.Timeout(connect=2.0, read=2.0),  # Add timeout
                retries=urllib3.Retry(
                    total=3,
                    backoff_factor=0.1,
                    status_forcelist=[500, 502, 503, 504]
                )
            )

            if response.status != 200:
                raise Exception(f"Extension returned status code: {response.status}")

            data = json.loads(response.data.decode('utf-8'))
            return json.loads(data['SecretString']) if 'SecretString' in data else None

        except Exception as e:
            logger.error(f"Extension request failed: {e}")
            raise

    def _get_secret_from_api(self, secret_arn):
        """Retrieve secret directly from AWS Secrets Manager"""
        try:
            client = self.session.client('secretsmanager')
            response = client.get_secret_value(SecretId=secret_arn)
            return json.loads(response['SecretString']) if 'SecretString' in response else None
        except ClientError as e:
            logger.error(f"AWS API request failed: {e}")
            raise