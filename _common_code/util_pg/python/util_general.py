import traceback
import boto3
import sys
import csv
import os
import inspect
from datetime import datetime
from psycopg2.extras import execute_values, RealDictCursor

import psycopg2
import psycopg2.extras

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


def publish_error_message(message,
                          env_region = os.getenv("ENV_REGION"),
                          env_sns_topic_error_arn = os.getenv("ENV_SNS_TOPIC_ERROR_ARN")
                          ):
    

    frame = inspect.stack()[1]
    filename = frame.filename

    return_message = {
                "status": "FAILED",
                "message": str(message),
                "filename": f'Cannot run {filename.split("/")[-1]}'
         }

    # sns_client = boto3.client('sns', region_name=env_region)
    # sns_client.publish(TopicArn=env_sns_topic_error_arn,
    #                    Message=repr(message),
    #                    Subject=filename.split("/")[-1]
    #                    )
    
    print(f'ERROR: Cannot run {filename.split("/")[-1]}, {str(message)}')
    print(traceback.format_exc())

    return return_message


def publish_success_message(message,
                          env_region = os.getenv("ENV_REGION"),
                          env_sns_topic_success_arn = os.getenv("ENV_SNS_TOPIC_SUCCESS_ARN")
                          ):
    

    frame = inspect.stack()[1]
    filename = frame.filename

    return_message = {
                "status": "SUCCESS",
                "message": str(message),
                "filename": f'FileName: {filename.split("/")[-1]}'
         }

    # sns_client = boto3.client('sns', region_name=env_region)
    # sns_client.publish(TopicArn=env_sns_topic_success_arn,
    #                    Message=repr(message),
    #                    Subject=filename.split("/")[-1]
    #                    )
    
    print(f'SUCCESS: FileName {filename.split("/")[-1]}, {str(message)}')

    return return_message


def make_display_status(status, nct_id, stage_id):

    # THE DISPLAY ENROLLMENT/ SMART MATCH STATUS NEED TO STORED IN THIS FORMAT
    # display_enrollment_status = {
    #     'nct_id_1': {   'stage_id_1': { 'stage_status_id_11': {'stage_title': 'xxxxx', 'stage_status_title': 'xxxxx11'}},
    #                     'stage_id_2': { 'stage_status_id_21': {'stage_title': 'yyyyy', 'stage_status_title': 'yyyyy21'}}
    #                 },
    #     'nct_id_2': {   'stage_id_1': { 'stage_status_id_11': {'stage_title': 'xxxxx', 'stage_status_title': 'xxxxx11'}},
    #                     'stage_id_2': { 'stage_status_id_21': {'stage_title': 'yyyyy', 'stage_status_title': 'yyyyy21'}}
    #                 }
    #     }

    result = ""
    if len(status) == 0:
        return result
    
    result_list = []
    for nct_id_key in status:
        if nct_id != "" and nct_id_key != nct_id:
            continue        
        stage_status = ""
        for stage_id_key in status.get(nct_id_key):
            if stage_id != "":
                if stage_id != "" and stage_id_key != stage_id:
                    continue
            for stage_status_id in status.get(nct_id_key).get(stage_id_key):
                stage_status = ", ".join(filter(None,[stage_status,status.get(nct_id_key).get(stage_id_key).get(stage_status_id).get('stage_status_title')]))
        if stage_status != "" and nct_id == "":
                stage_status= ": ".join(filter(None,[nct_id_key,stage_status]))
        result_list.append(stage_status)

    result = ' | '.join(filter(None, result_list))    
    return result


def make_output_results(results):
    try:
        output_results = []

        for row in results:
            out = {}
            out = dict(row)
            output_results.append(out.copy())    

        return output_results
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    
def create_postgres_connection(username 
                              ,password
                              ,endpoint_url
                              ,database):
    try:
        print("NOTE: Creating postgres Connection for URL: ", endpoint_url)
        connection = psycopg2.connect(user=username
                                     ,password=password
                                     ,host=endpoint_url
                                     ,database=database)
        return connection
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg

def run_query(postgres_connection, query):

    try:
        cursor = postgres_connection.cursor(cursor_factory = psycopg2.extras.RealDictCursor)
        cursor.execute(query)

        results = []
        if cursor.rowcount > 0:
            try:
                results = cursor.fetchall()
            except Exception as e:
                print(f"NOTE: Exception fetching results: {str(e)}")

        cursor.close()
        postgres_connection.commit()
        return results
    
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg


def run_pg_sql_query(postgres_connection, sql_query_file_path, sql_query_file_name):
    try:

        print("NOTE: Getting Data from Postgres DB. Executing query:", sql_query_file_name)

        # Read Query File
        query = read_local_file(sql_query_file_path +'/' + sql_query_file_name)
        results = run_query(postgres_connection, query)

        #Parse Results in List
        output_results = []
        if len(results) > 0:
            output_results = make_output_results(results)

        return output_results

    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg



def insert_into_pg(postgres_connection, table, insert_list, schema_name = 'kitsa'):
    try:

        print("Note: Inserting " + str(len(insert_list)) + " into Kitsa AACT postgres Table:", table)

        if len(insert_list) == 0:
            return

        columns = insert_list[0].keys()

        sql = "INSERT INTO " + schema_name + "." + table + " ({}) VALUES %s".format(','.join(columns))

        # create a new cursor
        cursor = postgres_connection.cursor()

        # convert values to list of lists
        values = [tuple([value for value in row.values()]) for row in insert_list]

        execute_values(cursor,sql,values)
        # commit the changes to the database
        postgres_connection.commit()

    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    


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