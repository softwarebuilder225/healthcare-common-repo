# utils.py
import os
import json
import time
import boto3
import logging
import requests
from typing import List, Dict
from datetime import datetime
import traceback
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import serialization
import jwt
import uuid

logger = logging.getLogger(__name__)


def get_ssm_parameter_value(name: str, with_decryption: bool = False) -> str:
    """Get parameter value from AWS SSM Parameter Store."""
    ssm_client = boto3.client('ssm', region_name=os.getenv('AWS_REGION', 'us-east-1'))
    raw_response = ssm_client.get_parameter(Name=name, WithDecryption=with_decryption)
    return raw_response['Parameter']['Value']


def get_access_token(token_url: str, client_assertion: str) -> str:
    """Get access token using client assertion."""
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    data = {
        'grant_type': 'client_credentials',
        'client_assertion_type': 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',
        'client_assertion': client_assertion,
        'scope': 'system/*.read'
    }
    response = requests.post(token_url, headers=headers, data=data)
    response.raise_for_status()
    return response.json()['access_token']


def poll_and_download(status_url: str, access_token: str, output_dir: str):
    """Poll export status and download files when ready."""
    headers = {'Authorization': f'Bearer {access_token}'}
    max_attempts = 240  # 8 hours with 2-minute intervals

    for attempt in range(max_attempts):
        response = requests.get(status_url, headers=headers)
        response.raise_for_status()
        data = response.json()

        if 'error' in data:
            raise Exception(f"Export error: {data['error']}")

        if 'output' in data:
            download_files(data['output'], headers, output_dir)
            break

        if attempt < max_attempts - 1:
            time.sleep(120)  # 2-minute polling interval


def download_files(output_files: List[dict], headers: dict, output_dir: str):
    """Download files from the given URLs."""
    type_counts = {}
    
    for file_info in output_files:
        file_type = file_info['type']
        file_url = file_info['url']

        type_counts[file_type] = type_counts.get(file_type, 0) + 1
        output_file = os.path.join(output_dir, f"{file_type}_{type_counts[file_type]}.ndjson")

        response = requests.get(file_url, headers=headers, stream=True)
        response.raise_for_status()

        with open(output_file, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)


def run_bash_script(script_path: str, config: Dict) -> bool:
    """Execute bash script with given configuration."""
    if not script_path or not os.path.exists(script_path):
        raise ValueError('Invalid bash script pathname')

    os.chmod(script_path, 0o755)
    config_json = json.dumps(config)

    try:
        result = subprocess.run(
            [script_path, config_json],
            env=dict(os.environ),
            check=True
        )
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Error in bash execution: {e}")
        return False
    


def generate_client_assertion(client_id,
                              access_token_url,
                              private_key,
                              kid,
                              algorithm):
    """Generate JWT token for client assertion"""
    try:
        headers = {
            'kid': kid,
            'typ': 'JWT',
            'alg': algorithm,
        }
        payload = {
            'iss': client_id,
            'sub': client_id,
            'aud': access_token_url,
            'exp': int((datetime.utcnow() + timedelta(minutes=60)).timestamp()),
            'iat': int(datetime.utcnow().timestamp()),
            'jti': str(uuid.uuid4())
        }
        
        
        # Use the PEM string directly with jwt.encode
        token = jwt.encode(
            payload,
            private_key,  # Just use the PEM string directly
            algorithm=algorithm,  # Use the algorithm passed as parameter
            headers=headers
        )
        return token
    except Exception as e:
        print(f"Error generating client assertion: {e}")
        print(f"Stack trace: {traceback.format_exc()}")
        return None