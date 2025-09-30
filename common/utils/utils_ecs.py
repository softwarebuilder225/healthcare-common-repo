import json
import logging
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class TaskDefinitionInfo:
    """Container for ECS task definition information"""
    task_definition_arn: str
    container_name: str
    max_cpu: str
    max_memory: str


@dataclass
class FargateClusterInfo:
    name: str
    tasks: Dict[str, TaskDefinitionInfo]


@dataclass
class FargateTaskRequest:
    """Request parameters for starting a Fargate task"""
    pipeline_id: str
    stages: List[str]
    run_id: int
    cpu: int
    memory: int
    task_definition_info: TaskDefinitionInfo
    run_config: Dict[str, Any]
    cluster_name: Optional[str] = None
    subnet_ids: Optional[List[str]] = None
    security_group_ids: Optional[List[str]] = None


class ECSFargateHelper:
    """Helper class for managing ECS Fargate tasks for pipeline execution"""

    def __init__(self):
        self.settings = get_settings()
        self.ssm_client = None
        self.ecs_client = None
        self._initialize_clients()

    def _initialize_clients(self):
        """Initialize AWS clients"""
        try:
            session = boto3.Session()
            self.ssm_client = session.client('ssm', region_name=self.settings.ENV_REGION)
            self.ecs_client = session.client('ecs', region_name=self.settings.ENV_REGION)
        except NoCredentialsError as e:
            logger.error(f"AWS credentials not found: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize AWS clients: {str(e)}")
            raise

    async def get_cluster_info(self, parameter_store_path: str) -> FargateClusterInfo:
        """
        Retrieve task definition information from AWS Parameter Store

        Args:
            parameter_store_path: Path to parameter in SSM Parameter Store

        Returns:
            TaskDefinitionInfo object with task details

        Raises:
            ValueError: If parameter not found or malformed
            ClientError: If AWS API call fails
        """
        try:
            logger.info(f"Retrieving task info from parameter store: {parameter_store_path}")

            response = self.ssm_client.get_parameter(
                Name=parameter_store_path,
                WithDecryption=True
            )

            parameter_value = response['Parameter']['Value']

            try:
                task_info = json.loads(parameter_value)

                return FargateClusterInfo(
                    name=task_info['cluster_name'],
                    tasks={
                        value['task_name']: TaskDefinitionInfo(
                            task_definition_arn=value['task_definition_arn'],
                            container_name=value['container_name'],
                            max_cpu=value['max_cpu'],
                            max_memory=value['max_memory']
                        ) for value in task_info['tasks']}
                )
            except (json.JSONDecodeError, IndexError, TypeError) as e:
                raise ValueError(f"Failed to parse task info from parameter store: {str(e)}")

        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ParameterNotFound':
                raise ValueError(f"Parameter not found in parameter store: {parameter_store_path}")
            else:
                logger.error(f"AWS SSM error: {str(e)}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error retrieving task info: {str(e)}")
            raise

    def _build_container_overrides(self, request: FargateTaskRequest) -> Dict[str, Any]:
        """Build container overrides for the ECS task"""

        # Build environment variables from run config
        environment_vars = [
            {"name": "PIPELINE_ID", "value": request.pipeline_id},
            {"name": "RUN_ID", "value": str(request.run_id)},
            {"name": "OPERATION", "value": ','.join(request.stages)},
            {"name": "PAYLOAD", "value": json.dumps(request.run_config.get('payload', {}))},
            # {"name": "DRYRUN", "value": "true"},
        ]

        container_override = {
            "name": request.task_definition_info.container_name,
            "cpu": request.cpu,
            "memory": request.memory,
            "environment": environment_vars
        }

        return {
            "containerOverrides": [container_override]
        }

    def _get_network_configuration(self, request: FargateTaskRequest) -> Dict[str, Any]:
        """Build network configuration for the Fargate task"""
        ssm_client  = boto3.client('ssm', region_name=self.settings.ENV_REGION)
        ec2_client  = boto3.client('ec2', region_name=self.settings.ENV_REGION)

        # Use provided network config or defaults
        kitsa_operations_infra_rds_sg = ssm_client.get_parameter(
            Name=f'/{self.settings.PROJECT_NAME}/{self.settings.STAGE}/cdk/kitsa_pre_cicd_infra/sg/rds_within_vpc/sg_id'
        ).get('Parameter', {}).get('Value')
        infra_vpc_id = ssm_client.get_parameter(
            Name=f'/{self.settings.PROJECT_NAME}/{self.settings.STAGE}/cdk/kitsa_pre_cicd_infra/vpc_id'
        ).get('Parameter', {}).get('Value')

        subnets_response = ec2_client.describe_subnets(
            Filters=[
                {'Name': 'vpc-id', 'Values': [infra_vpc_id]},
                {'Name': 'map-public-ip-on-launch', 'Values': ['false']}
            ]
        )

        private_isolated_subnets = []
        for subnet in subnets_response['Subnets']:
            subnet_id = subnet['SubnetId']
            private_isolated_subnets.append(subnet_id)

        if not private_isolated_subnets:
            raise ValueError("No subnet IDs")

        network_config = {
            "awsvpcConfiguration": {
                "subnets": private_isolated_subnets,
                'securityGroups': [kitsa_operations_infra_rds_sg],
                "assignPublicIp": "DISABLED"
            }
        }

        return network_config
    
    async def start_fargate_task(self, request: FargateTaskRequest) -> str:
        """
        Start an ECS Fargate task

        Args:
            request: FargateTaskRequest with all necessary information

        Returns:
            Task ARN of the started task

        Raises:
            ClientError: If ECS API call fails
            ValueError: If required parameters are missing
        """
        try:
            cluster_name = request.cluster_name or getattr(self.settings, 'ECS_CLUSTER_NAME', 'default')

            logger.info(f"Starting Fargate task for pipeline {request.pipeline_id}, run {request.run_id}")

            # Build task run request
            run_task_params = {
                "cluster": cluster_name,
                "taskDefinition": request.task_definition_info.task_definition_arn,
                "launchType": "FARGATE",
                "overrides": self._build_container_overrides(request),
                "networkConfiguration": self._get_network_configuration(request),
                "tags": [
                    {"key": "PipelineId", "value": request.pipeline_id},
                    {"key": "RunId", "value": str(request.run_id)},
                ]
            }

            # Start the task
            response = self.ecs_client.run_task(**run_task_params)

            if response['failures']:
                failures = response['failures']
                logger.error(f"Failed to start some tasks: {failures}")
                raise ValueError(f"Failed to start Fargate task: {failures}")

            if not response['tasks']:
                raise ValueError("No tasks were started")

            task_arn = response['tasks'][0]['taskArn']
            logger.info(f"Successfully started Fargate task: {task_arn}")

            return task_arn

        except ClientError as e:
            logger.error(f"ECS API error starting task: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error starting Fargate task: {str(e)}")
            raise

    async def get_task_status(self, task_arn: str, cluster_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get the current status of an ECS task

        Args:
            task_arn: ARN of the task to check
            cluster_name: ECS cluster name

        Returns:
            Dictionary with task status information
        """
        try:
            cluster_name = cluster_name or getattr(self.settings, 'ECS_CLUSTER_NAME', 'default')

            response = self.ecs_client.describe_tasks(
                cluster=cluster_name,
                tasks=[task_arn]
            )

            if not response['tasks']:
                raise ValueError(f"Task not found: {task_arn}")

            task = response['tasks'][0]

            return {
                "task_arn": task['taskArn'],
                "last_status": task.get('lastStatus'),
                "desired_status": task.get('desiredStatus'),
                "health_status": task.get('healthStatus'),
                "created_at": task.get('createdAt'),
                "started_at": task.get('startedAt'),
                "stopped_at": task.get('stoppedAt'),
                "stop_code": task.get('stopCode'),
                "stopped_reason": task.get('stoppedReason')
            }

        except ClientError as e:
            logger.error(f"ECS API error getting task status: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error getting task status: {str(e)}")
            raise

    async def stop_task(self, task_arn: str, reason: str = "User requested cancellation", cluster_name: Optional[str] = None) -> bool:
        """
        Stop a running ECS task

        Args:
            task_arn: ARN of the task to stop
            reason: Reason for stopping the task
            cluster_name: ECS cluster name

        Returns:
            True if task was stopped successfully
        """
        try:
            cluster_name = cluster_name or getattr(self.settings, 'ECS_CLUSTER_NAME', 'default')

            logger.info(f"Stopping task {task_arn} with reason: {reason}")

            response = self.ecs_client.stop_task(
                cluster=cluster_name,
                task=task_arn,
                reason=reason
            )

            logger.info(f"Successfully stopped task: {task_arn}")
            return True
            
        except ClientError as e:
            logger.error(f"ECS API error stopping task: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error stopping task: {str(e)}")
            raise
