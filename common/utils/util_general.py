import boto3
import logging
from typing import List
import sys
import csv
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

logger = logging.getLogger(__name__)

def read_local_file(file_fullpath):
    with open(file_fullpath) as f:
        data = f.read()
    return data


def read_test_file(file_name):
    import datetime, os
    from decimal import Decimal
    def tzutc():
        pass
    def tzlocal():
        pass
    with open(os.getcwd()+"/tmp_test_files//"+file_name) as f:
        data = f.read()
    return data

def write_val_to_file(var,name_of_file):
    original_stdout = sys.stdout
    with open(str(name_of_file), 'w') as f:
        sys.stdout = f
        print(var)
        sys.stdout = original_stdout


def get_ssm_parameter_value(name: str, region: str = 'us-east-1', with_decryption: bool = False) -> str:

    try:
        ssm_client      = boto3.client('ssm', region_name = region)
        raw_response    = ssm_client.get_parameter(Name = name, WithDecryption = with_decryption)
        return raw_response['Parameter']['Value']
    except Exception as e:
        print(f"Error retrieving SSM parameter {name}: {str(e)}")
        return None


def convert_csv_to_json(file_path,file_name,encoding='utf-8-sig'):

    output = []
    full_path = file_path+'/'+file_name

    with open(full_path,mode='r',encoding=encoding) as csvfile:
       reader = csv.DictReader(csvfile)

       #Find Headers
       headers = reader.fieldnames
       
       #Append each row of CSV to output list
       for row in reader:
            datarow = {}
            for column in headers:
                datarow[column] = row[column]             
            output.append(datarow)
    return output


def s3_key_exists(bucket: str, key: str) -> bool:
    import botocore.exceptions
    s3 = boto3.client('s3')
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Code'] in ('404', 'NoSuchKey'):
            return False
        raise


def download_from_s3(bucket: str, key: str) -> bytes:
    s3       = boto3.client('s3')
    response = s3.get_object(Bucket=bucket, Key=key)
    return response['Body'].read()


def upload_to_s3(bucket: str, key: str, data: bytes, content_type: str = 'application/octet-stream') -> None:
    s3 = boto3.client('s3')
    s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)


def filename_from_url(url: str) -> str:
    """Derive a filename from a URL, falling back to .html for extensionless paths."""
    from urllib.parse import urlparse
    path = urlparse(url).path.rstrip('/')
    name = path.rsplit('/', 1)[-1] if '/' in path else path
    return name if ('.' in name) else f"{name or 'document'}.html"


def download_url(url: str, timeout: int = 30) -> bytes:
    """Fetch URL content, raising on HTTP errors."""
    import requests as req_lib
    response = req_lib.get(
        url,
        timeout=timeout,
        headers={'User-Agent': 'Mozilla/5.0 (compatible; KitsaBot/1.0)'},
    )
    response.raise_for_status()
    return response.content


async def insert_batch_to_table(session: AsyncSession, ModelClass, records: List[dict], batch_size: int = 1000, on_conflict_do_nothing: bool = False):
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]

        stmt = insert(ModelClass).values(batch)

        if on_conflict_do_nothing:
            stmt = stmt.on_conflict_do_nothing()

        await session.execute(stmt)

    await session.commit()
    logger.debug(f'{len(records)} records inserted into {ModelClass.__table__.name}.')
