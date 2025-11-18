import os
import json

from common.utils.config_settings import get_settings


def get_pipeline_templates():
    settings = get_settings()
    project_name = settings.PROJECT_NAME
    stage = settings.STAGE

    mock_folder_path = os.path.join(os.path.dirname(__file__), 'mock')
    mock_files = sorted([f for f in os.listdir(mock_folder_path) if f.endswith('.json')])

    templates = []
    for mock_file in mock_files:
        with open(os.path.join(mock_folder_path, mock_file), 'r') as f:
            file_content = f.read()

            try:
                template = json.loads(file_content)
                param_suffix = template["ecs_params"]
                template["ecs_params"] = f'/{project_name}/{stage}/{param_suffix}'
            except json.JSONDecodeError as jde:
                print(f"Error decoding JSON from file {mock_file}: {str(jde)}")
                continue
            templates.append(template)

    return templates
