import re
import json
import boto3
import logging

from datetime import datetime
from typing import Optional, Dict, Any
from botocore.exceptions import ClientError

from common.utils.config_settings import get_settings
from common.utils.util_general import get_ssm_parameter_value


logger = logging.getLogger(__name__)


class EventBridgeSchedulerHelper:
    """Helper class to manage AWS EventBridge Scheduler operations for pipeline recurring runs"""
    
    def __init__(self):
        self.settings = get_settings()

        self.scheduler = boto3.client('scheduler', region_name=self.settings.ENV_REGION)
        self.ecs_subnets = self.settings.PRIVATE_SUBNET_IDS
        self.ecs_security_groups = [self.settings.SECURITY_GROUP_ID]
        self.eventbridge_role_arn = get_ssm_parameter_value(f'/{self.settings.PROJECT_NAME}/{self.settings.STAGE}/eventbridge/scheduler_role_arn')

    def _convert_schedule_expression(self, schedule_type: str, schedule_expression: str) -> str:
        """
        Convert schedule expression to EventBridge format
        
        Args:
            schedule_type: Type of schedule (interval, cron, daily, weekly, monthly)
            schedule_expression: The schedule expression
            
        Returns:
            EventBridge-compatible schedule expression
        """
        # EventBridge supports both 'rate()' and 'cron()' expressions
        if schedule_type == 'interval':
            # Convert interval to rate expression
            # Expected format: "30 minutes", "1 hour", "2 days"
            return f"rate({schedule_expression})"
        elif schedule_type == 'cron':
            # Already in cron format, just wrap it
            # Expected format: "0 12 * * ? *" (without 'cron()' wrapper)
            if not schedule_expression.startswith('cron('):
                return f"cron({schedule_expression})"
            return schedule_expression
        elif schedule_type == 'daily':
            # Expected format: "14:30" (HH:MM in UTC)
            hour, minute = schedule_expression.split(':')
            return f"cron({minute} {hour} * * ? *)"
        elif schedule_type == 'weekly':
            # Expected format: "MON,WED,FRI:14:30"
            days, time = schedule_expression.split(':')[0], ':'.join(schedule_expression.split(':')[1:])
            hour, minute = time.split(':')
            # Convert day names to EventBridge format (MON,WED -> 2,4)
            day_map = {'MON': '2', 'TUE': '3', 'WED': '4', 'THU': '5', 'FRI': '6', 'SAT': '7', 'SUN': '1'}
            day_numbers = ','.join([day_map[d.upper()] for d in days.split(',')])
            return f"cron({minute} {hour} ? * {day_numbers} *)"
        elif schedule_type == 'monthly':
            # Expected format: "1,15:14:30" (days of month:time)
            days, time = schedule_expression.split(':')[0], ':'.join(schedule_expression.split(':')[1:])
            hour, minute = time.split(':')
            return f"cron({minute} {hour} {days} * ? *)"
        else:
            raise ValueError(f"Unsupported schedule type: {schedule_type}")
        
    def extract_account_name(self, arn: str) -> str:
        """
        Extract AWS account ID from ARN
        
        Args:
            arn: The ARN string
        Returns:
            The AWS account ID
        """
        match = re.match(r'arn:aws:.*:(\d{12}):.*', arn)
        if match:
            return match.group(1)
        else:
            raise ValueError(f"Invalid ARN format: {arn}")
    
    def create_schedule(
        self,
        schedule_name: str,
        schedule_type: str,
        schedule_expression: str,
        ecs_cluster_name: str,
        ecs_task_definition_arn: str,
        container_name: str,
        run_config: Dict[str, str],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        state: str = 'ENABLED'
    ) -> str:
        """
        Create a new EventBridge schedule for a recurring pipeline run
        
        Args:
            schedule_name: the unique schedule name
            schedule_type: Type of schedule (interval, cron, daily, weekly, monthly)
            schedule_expression: Schedule expression in appropriate format
            run_config: Configuration to pass to the pipeline run
            start_date: Optional start date for the schedule
            end_date: Optional end date for the schedule
            state: Initial state ('ENABLED' or 'DISABLED')
            
        Returns:
            Schedule ARN
        """
        try:
            eb_expression = self._convert_schedule_expression(schedule_type, schedule_expression)
            aws_account_id = self.extract_account_name(ecs_task_definition_arn)

            logger.info(f"Creating EventBridge schedule: {schedule_name} with expression: {eb_expression}")

            schedule_config = {
                'Name': schedule_name,
                'ScheduleExpression': eb_expression,
                'FlexibleTimeWindow': {'Mode': 'OFF'},
                'State': state,
                'Target': {
                    'Arn': f'arn:aws:ecs:{self.settings.ENV_REGION}:{aws_account_id}:cluster/{ecs_cluster_name}',
                    'RoleArn': self.eventbridge_role_arn,
                    'EcsParameters': {
                        'TaskDefinitionArn': ecs_task_definition_arn,
                        'LaunchType': 'FARGATE',
                        # 'PlatformVersion': 'LATEST',
                        'NetworkConfiguration': {
                            'awsvpcConfiguration': {
                                'Subnets': self.ecs_subnets,
                                'SecurityGroups': self.ecs_security_groups,
                                'AssignPublicIp': 'DISABLED'
                            }
                        },
                        'ContainerOverrides': [
                            {
                                'Name': container_name,
                                'Environment': [{
                                    'Name': key,
                                    'Value': str(value)
                                } for key, value in run_config.items()]
                            }
                        ]
                    },
                    'Input': json.dumps({
                        'containerOverrides': [{
                            'name': container_name,
                            'environment': [{
                                'name': key,
                                'value': value
                            } for key, value in run_config.items()]
                        }]
                    })
                }
            }

            # Optional start/end dates
            if start_date:
                schedule_config['StartDate'] = start_date
            if end_date:
                schedule_config['EndDate'] = end_date

            response = self.scheduler.create_schedule(**schedule_config)
            logger.info(f"Successfully created schedule: {response['ScheduleArn']}")
            return response['ScheduleArn']

        except ClientError as e:
            logger.error(f"Failed to create EventBridge schedule: {str(e)}")
            raise Exception(f"EventBridge schedule creation failed: {e.response['Error']['Message']}")
        except Exception as e:
            logger.error(f"Unexpected error creating schedule: {str(e)}")
            raise

    def update_schedule(
        self,
        schedule_name: str,
        schedule_type: Optional[str] = None,
        schedule_expression: Optional[str] = None,
        container_name: Optional[str] = None,
        run_config: Optional[Dict[str, str]] = None,
        state: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> str:
        """
        Update an existing EventBridge schedule
        
        Args:
            schedule_name: The unique schedule name
            schedule_type: Optional updated schedule type
            schedule_expression: Optional updated schedule expression
            run_config: Optional updated run configuration
            state: Optional updated state ('ENABLED' or 'DISABLED')
            start_date: Optional updated start date
            end_date: Optional updated end date
            
        Returns:
            Schedule ARN
        """
        try:
            # Get current schedule configuration
            current = self.scheduler.get_schedule(Name=schedule_name)
            
            # Build update parameters starting with current values
            update_params = {
                'Name': schedule_name,
                'ScheduleExpression': current['ScheduleExpression'],
                'FlexibleTimeWindow': current['FlexibleTimeWindow'],
                'Target': current['Target'],
                'State': current.get('State', 'ENABLED')
            }
            
            # Update schedule expression if provided
            if schedule_type and schedule_expression:
                update_params['ScheduleExpression'] = self._convert_schedule_expression(
                    schedule_type, schedule_expression
                )
            
            # Update state if provided
            if state:
                update_params['State'] = state
            
            # Update run configuration in environment variables if provided
            if run_config:
                existing_input = update_params['Target']['Input']
                if existing_input:
                    input_json = json.loads(existing_input)
                else:
                    if not container_name:
                        raise Exception('container_name is required when updating run_config')
                    input_json = [{
                        'name': container_name,
                        'environment': []
                    }]

                existing_env_vars = input_json['containerOverrides'][0].get('environment', [])
                env_vars = {env['name']: env['value'] for env in existing_env_vars}
                env_vars.update(run_config)
                input_json['containerOverrides'][0]['environment'] = [{'name': k, 'value': str(v)} for k, v in env_vars.items()]
                update_params['Target']['Input'] = json.dumps(input_json)

            # Update date constraints
            if start_date is not None:
                update_params['StartDate'] = start_date
            elif 'StartDate' in current:
                update_params['StartDate'] = current['StartDate']
            
            if end_date is not None:
                update_params['EndDate'] = end_date
            elif 'EndDate' in current:
                update_params['EndDate'] = current['EndDate']

            response = self.scheduler.update_schedule(**update_params)
            logger.info(f"Successfully updated schedule: {schedule_name}")
            return response['ScheduleArn']

        except ClientError as e:
            logger.error(f"Failed to update EventBridge schedule: {str(e)}")
            raise Exception(f"EventBridge schedule update failed: {e.response['Error']['Message']}")
        except Exception as e:
            logger.error(f"Unexpected error updating schedule: {str(e)}")
            raise

    def delete_schedule(self, schedule_name: str) -> bool:
        """
        Delete an EventBridge schedule
        
        Args:
            schedule_name: schedule name
            
        Returns:
            True if successful
        """
        try:
            self.scheduler.delete_schedule(Name=schedule_name)
            logger.info(f"Successfully deleted schedule: {schedule_name}")
            return True
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                logger.warning(f"Schedule not found: {schedule_name}")
                return True  # Already deleted
            logger.error(f"Failed to delete EventBridge schedule: {str(e)}")
            raise Exception(f"EventBridge schedule deletion failed: {e.response['Error']['Message']}")
        except Exception as e:
            logger.error(f"Unexpected error deleting schedule: {str(e)}")
            raise
    
    def pause_schedule(self, schedule_name: str) -> str:
        """Pause (disable) a schedule"""
        return self.update_schedule(schedule_name, state='DISABLED')
    
    def resume_schedule(self, schedule_name: str) -> str:
        """Resume (enable) a schedule"""
        return self.update_schedule(schedule_name, state='ENABLED')
    
    def get_schedule(self, schedule_name: str) -> Dict[str, Any]:
        """
        Get schedule details from EventBridge
        
        Args:
            schedule_name: The unique schedulde name
            
        Returns:
            Schedule details dictionary
        """
        try:
            response = self.scheduler.get_schedule(Name=schedule_name)
            return response
        except ClientError as e:
            if e.response['Error']['Code'] == 'ResourceNotFoundException':
                return None
            logger.error(f"Failed to get EventBridge schedule: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error getting schedule: {str(e)}")
            raise


# Singleton instance
eventbridge_helper = EventBridgeSchedulerHelper()


if __name__ == '__main__':
    # eventbridge_helper.create_schedule()
    # test = eventbridge_helper.update_schedule(
    #     schedule_name='modmed-patshcema-loader-scheduler-10',
    #     run_config={
    #         'PIPELINE_ID': 'modmed-patshcema-loader'
    #     },
    #     container_name='kitsa-ehr-task-stack-etl-container',
    #     state='DISABLED'
    # )
    eventbridge_helper.delete_schedule('modmed-patshcema-loader-scheduler-10')
