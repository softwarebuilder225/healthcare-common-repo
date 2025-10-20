from common.utils.config_settings import get_settings


def get_pipeline_templates():
    settings = get_settings()
    project_name = settings.PROJECT_NAME
    stage = settings.STAGE

    return [
        {
            "pipeline_id": "ctgov",
            "pipeline_name": "Refresh the AACT ctgov Data",
            "pipeline_description": "Refresh the AACT Ctgov data",
            "stages": [
                {
                    "stage_id": "clone",
                    "stage_name": "Clone the AACT Ctgov Data",
                    "stage_description": "Clone the AACT Ctgov data and load it to database",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 8192,
                        "memory": 16384
                    },
                    "parameters": []
                },
                {
                    "stage_id": "map",
                    "stage_name": "Map the AACT Ctgov Data",
                    "stage_description": "Map the AACT Ctgov data and load it to database",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 2048,
                        "memory": 4096
                    },
                    "parameters": []
                },
                {
                    "stage_id": "post",
                    "stage_name": "Post the AACT Ctgov Data",
                    "stage_description": "Post the AACT Ctgov data and load it to database",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 1024,
                        "memory": 2048
                    },
                    "parameters": []
                }
            ],
            "parameters": [],
            "ecs_params": f"/{project_name}/{stage}/aact/pipeline/tasks"
        },
        {
            "pipeline_id": "ehr_etl_pipeline",
            "pipeline_name": "Retrieve and load the EHR Data to FHIR and patschema",
            "pipeline_description": "Extract, transform and load the FHIR data",
            "stages": [
                {
                    "stage_id": "download",
                    "stage_name": "Download the FHIR",
                    "stage_description": "Download the FHIR data into s3 bucket",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 1024,
                        "memory": 2048
                    },
                    "parameters": [
                        {
                            "name": "since_days",
                            "param_type": "number",
                            "default": 7
                        }
                    ]
                },
                {
                    "stage_id": "load_to_fhir",
                    "stage_name": "Load the FHIR data to fhir schema",
                    "stage_description": "Transform and load the data into FHIR schema",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 8192,
                        "memory": 16384
                    },
                    "parameters": []
                },
                {
                    "stage_id": "load_to_patschema",
                    "stage_name": "Load data from FHIR schema to patschema schema",
                    "stage_description": "Loading data from the FHIR schema into patschema to make them visible in UI",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 4096,
                        "memory": 8192
                    },
                    "parameters": [
                        {
                            "name": "max_workers",
                            "param_type": "number",
                            "default": 10
                        },
                        {
                            "name": "batch_size",
                            "param_type": "number",
                            "default": 1000
                        }
                    ]
                },
                {
                    "stage_id": "download_docs",
                    "stage_name": "Download the documents",
                    "stage_description": "Download diagnostic reports from the external URL to internal s3 bucket",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 2048,
                        "memory": 4096
                    },
                    "parameters": []
                },
                {
                    "stage_id": "docs_ocr",
                    "stage_name": "Perform OCR for the documents",
                    "stage_description": "Performing the OCR for all the diagnostic reports.",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 4096,
                        "memory": 8192
                    },
                    "parameters": []
                },
                {
                    "stage_id": "post_process",
                    "stage_name": "Post-process for some data",
                    "stage_description": "Calculating additional data like last_seen_date",
                    "stage_run_config": {},
                    "resource_config": {
                        "cpu": 2048,
                        "memory": 4096
                    },
                    "parameters": []
                }
            ],
            "parameters": [
                {
                    "name": "ehr",
                    "param_type": "select",
                    "choices": ["modmed", "nextgen", "sevocity"],
                    "default": "modmed"
                },
                {
                    "name": "org_id",
                    "param_type": "text",
                    "default": "crpauraderm"
                }
            ],
            "ecs_params": f"/{project_name}/{stage}/ehr/pipeline/tasks"
        }
    ]
