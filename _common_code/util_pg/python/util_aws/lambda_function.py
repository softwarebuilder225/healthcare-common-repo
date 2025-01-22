import os
import json
import boto3
import logging
import importlib


logger = logging.getLogger(__file__)


class AwsLambdaHelper:

    force_run_lambda: bool
    is_local: bool = bool(os.getenv('IS_LOCAL'))

    def __init__(self, region_name: str, force_run_lambda: bool = False):
        self.client = boto3.client('lambda', region_name=region_name)
        self.force_run_lambda = force_run_lambda or bool(os.getenv('FORCE_RUN_LAMBDA'))

    @staticmethod
    def run_function_from_module(module_path: str, *args, **kwargs):
        # Import the module dynamically
        function = importlib.import_module(module_path)

        # Get the function by name using getattr
        # function = getattr(module, function_name)

        # Call the function with the provided arguments
        return function(*args, **kwargs)

    def invoke(self, function_name: str, payload: dict, invocation_type: str = 'Event'):
        if not self.force_run_lambda and self.is_local:
            return self._invoke_local_function(function_module=function_name, payload=payload, invocation_type=invocation_type)
        else:
            return self._invoke_lambda(function_name, payload, invocation_type)

    def _invoke_local_function(self, function_module: str, payload: dict, invocation_type: str = 'Event'):
        logger.warning(f'Running {function_module} in {invocation_type} mode in local')
        response = self.__class__.run_function_from_module(function_module, **payload)
        logger.info(f'Executed {function_module} in LOCAL mode.')
        return response

    def _invoke_lambda(self, function_name: str, payload: dict, invocation_type: str = 'Event'):
        logger.debug(f'Running {function_name} in {invocation_type} mode.')
        response = self.client.invoke(
            FunctionName=function_name,
            InvocationType='Event',
            Payload=json.dumps(payload)
        )
        logger.info(f'Executed {function_name} in {invocation_type} mode.')
        return response
