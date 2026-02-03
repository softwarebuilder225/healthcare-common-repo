import boto3
import logging
from typing import List, Tuple, Optional, Any
import sys
import csv
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert
from .config_settings import get_settings

settings = get_settings()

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


async def insert_batch_to_table(session: AsyncSession, ModelClass, records: List[dict], batch_size: int = 1000, on_conflict_do_nothing: bool = False):
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]

        stmt = insert(ModelClass).values(batch)

        if on_conflict_do_nothing:
            stmt = stmt.on_conflict_do_nothing()

        await session.execute(stmt)

    await session.commit()
    logger.debug(f'{len(records)} records inserted into {ModelClass.__table__.name}.')


def get_bedrock_model_config(model_path: str) -> Tuple[bool, Optional[Any]]:
    """
    Check if the model is a Bedrock model and return configuration if it is.
    
    Args:
        model_path: The model path/identifier (e.g., "bedrock:anthropic.claude-v2")
        region: AWS region for Bedrock client (e.g., "us-east-1")
    
    Returns:
        Tuple of (is_bedrock: bool, bedrock_model: Optional[BedrockConverseModel])
        - If model is Bedrock: (True, BedrockConverseModel instance)
        - If model is not Bedrock: (False, None)
    
    Example:
        >>> is_bedrock, bedrock_model = get_bedrock_model_config(model_path, "us-east-1")
        >>> if is_bedrock:
        >>>     agent = Agent(model=bedrock_model, ...)
        >>> else:
        >>>     agent = Agent(model=model_path, ...)
    """
    if "bedrock" not in model_path:
        return False, None
    
    try:
        from pydantic_ai.models.bedrock import BedrockConverseModel
        from pydantic_ai.providers.bedrock import BedrockProvider

        region = settings.ENV_REGION
        
        bedrock_model_name = model_path.replace("bedrock:", "")
        logger.info(f"Configuring Bedrock model: {bedrock_model_name}, region: {region}")
        
        bedrock_client = boto3.client('bedrock-runtime', region_name=region)
        bedrock_model = BedrockConverseModel(
            model_name=bedrock_model_name,
            provider=BedrockProvider(bedrock_client=bedrock_client),
        )
        
        return True, bedrock_model
        
    except Exception as e:
        logger.error(f"Error configuring Bedrock model: {e}", exc_info=True)
        return False, None
