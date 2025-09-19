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




def get_criteria_weight_mapping(criteria_weight_category):

    criteria_weight = None

    if criteria_weight_category.lower() == 'highest':
        criteria_weight = 1.0
    elif criteria_weight_category.lower() == 'high':
        criteria_weight = 0.75
    elif criteria_weight_category.lower() == 'medium':
        criteria_weight = 0.5
    elif criteria_weight_category.lower() == 'low':
        criteria_weight = 0.25
    elif criteria_weight_category.lower() == 'lowest':
        criteria_weight = 0

    return criteria_weight


def get_criteria_weight_category(criteria_weight):
    if criteria_weight is None:
        criteria_weight_category = 'highest'
    elif criteria_weight <= 0.01:
        criteria_weight_category = 'lowest'
    elif criteria_weight <= 0.25:
        criteria_weight_category = 'low'
    elif criteria_weight <= 0.5:
        criteria_weight_category = 'medium'
    elif criteria_weight <= 0.75:
        criteria_weight_category = 'high'
    else:
        criteria_weight_category = 'highest'
    return criteria_weight_category


async def insert_batch_to_table(session: AsyncSession, ModelClass, records: List[dict], batch_size: int = 1000, on_conflict_do_nothing: bool = False):
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]

        stmt = insert(ModelClass).values(batch)

        if on_conflict_do_nothing:
            stmt = stmt.on_conflict_do_nothing()

        await session.execute(stmt)

    await session.commit()
    logger.debug(f'{len(records)} records inserted into {ModelClass.__table__.name}.')
