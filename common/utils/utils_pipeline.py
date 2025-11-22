import os
import logging
import traceback
import asyncio

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple, List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from common.utils.utils_email import send_email
from common.utils.config_settings import get_settings
from common.db.direct_async_db_connect import get_fresh_db_session
from common.sqlalchemy_models.operations.pipelines import (
    PipelineRunStatus, PipelineStageStatus, PipelineParameter,
    PipelineDefinition, PipelineStageDefinition, PipelineRun, PipelineRunDetail
)


logger = logging.getLogger(__name__)


def validate_schedule_expression(schedule_type: str, schedule_expression: str):
    """
    Validate schedule expression format based on schedule type
    
    Raises:
        HTTPException if validation fails
    """
    try:
        if schedule_type == 'interval':
            # Format: "30 minutes", "1 hour", "2 days"
            parts = schedule_expression.split()
            if len(parts) != 2:
                raise ValueError("Interval format should be '<number> <unit>' (e.g., '30 minutes')")
            
            value = int(parts[0])
            unit = parts[1].lower()
            
            valid_units = ['minute', 'minutes', 'hour', 'hours', 'day', 'days']
            if unit not in valid_units:
                raise ValueError(f"Unit must be one of: {', '.join(valid_units)}")
            
            if value <= 0:
                raise ValueError("Interval value must be positive")
                
        elif schedule_type == 'cron':
            # Basic cron validation (EventBridge will do full validation)
            # Format: "0 12 * * ? *" or "cron(0 12 * * ? *)"
            expr = schedule_expression.replace('cron(', '').replace(')', '')
            parts = expr.split()
            if len(parts) != 6:
                raise ValueError("Cron expression must have 6 fields: minute hour day-of-month month day-of-week year")
                
        elif schedule_type == 'daily':
            # Format: "14:30" (HH:MM in UTC)
            parts = schedule_expression.split(':')
            if len(parts) != 2:
                raise ValueError("Daily format should be 'HH:MM' (e.g., '14:30')")
            
            hour, minute = int(parts[0]), int(parts[1])
            if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                raise ValueError("Invalid time format. Hour: 0-23, Minute: 0-59")
                
        elif schedule_type == 'weekly':
            # Format: "MON,WED,FRI:14:30"
            if ':' not in schedule_expression:
                raise ValueError("Weekly format should be 'DAYS:HH:MM' (e.g., 'MON,WED:14:30')")
            
            days_part, time_part = schedule_expression.split(':', 1)
            days = days_part.split(',')
            
            valid_days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']
            for day in days:
                if day.upper() not in valid_days:
                    raise ValueError(f"Invalid day: {day}. Must be one of: {', '.join(valid_days)}")
            
            # Validate time part
            time_parts = time_part.split(':')
            if len(time_parts) != 2:
                raise ValueError("Time format should be 'HH:MM'")
            hour, minute = int(time_parts[0]), int(time_parts[1])
            if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                raise ValueError("Invalid time format. Hour: 0-23, Minute: 0-59")
                
        elif schedule_type == 'monthly':
            # Format: "1,15:14:30" (days of month:time)
            if ':' not in schedule_expression:
                raise ValueError("Monthly format should be 'DAYS:HH:MM' (e.g., '1,15:14:30')")
            
            days_part, time_part = schedule_expression.split(':', 1)
            days = days_part.split(',')
            
            for day in days:
                day_num = int(day)
                if not (1 <= day_num <= 31):
                    raise ValueError(f"Invalid day of month: {day}. Must be 1-31")
            
            # Validate time part
            time_parts = time_part.split(':')
            if len(time_parts) != 2:
                raise ValueError("Time format should be 'HH:MM'")
            hour, minute = int(time_parts[0]), int(time_parts[1])
            if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                raise ValueError("Invalid time format. Hour: 0-23, Minute: 0-59")
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid schedule expression for {schedule_type}: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error validating schedule expression: {str(e)}"
        )


class PipeLineBase:
    """ This class will be used as the base class of all the process for downloading, loading and so on
        need to implement the process method to perform and call run() method, which will do the followings automatically
            - status update when an exception occured. handle_exception method can be overwritten to customize the action
            - status update when the process is done. handle_success method can be overwritten to customize the action

        Usage example:
        class MyAwesomePipeline(PipeLineBase):
            pipeline_name = 'awesome'
            stage = 'initialize'

            async def process(self, session: AsyncSession) -> Dict[str, int]:
                return await do_anything_you_want_here()

        pipeline = MyAwesomePipeline(event, run_id, run_detail_id)
        await pipeline.run(session)
    """

    project_name    : str
    stage           : str

    pipeline_name   : str
    stage_name      : str
    env_region      : str

    is_local        : bool

    event           : Dict[str, Any]
    payload         : Dict[str, Dict[str, Any]]

    run_id          : int
    run_detail_id   : int

    __datastore_bucket_name: str = None
    __ehr_data_bucket_name: str = None
    __parameters : Dict[str, Any] = None

    def __init__(self, event: Dict[str, Any], run_id: int, run_detail_id: int):
        """Initialize the pipeline base with session and event details.
        Args:
            event (Dict[str, Any]): The event data containing pipeline and stage details.
            run_id (Optional[int]): The ID of the pipeline run, if available.
            run_detail_id (Optional[int]): The ID of the pipeline run detail, if available.
        """

        self.event = event

        self.project_name   = event['project_name']
        self.stage          = event['stage']

        self.is_local   = self.event.get('is_local', False)
        self.payload    = self.event.get('payload') or {}
        self.env_region = self.event.get('env_region')

        if not self.pipeline_name:
            raise Exception('pipeline_name should be specified in class level.')

        if not self.stage_name:
            raise Exception('stage_name should be specified in class level.')

        self.run_id         = run_id
        self.run_detail_id  = run_detail_id
        self.dry_run        = self.event.get('dry_run', False)

    @property
    def data_store_bucket(self) -> str:
        if not self.__datastore_bucket_name:
            settings = get_settings()
            self.__datastore_bucket_name = settings.DATASTORE_BUCKET

        return self.__datastore_bucket_name
    
    @property
    def ehr_data_bucket(self) -> str:
        if not self.__ehr_data_bucket_name:
            settings = get_settings()
            self.__ehr_data_bucket_name = settings.EHR_DATA_BUCKET

        return self.__ehr_data_bucket_name

    async def validate(self, session: AsyncSession) -> bool:
        """This method validates the pipeline name and stage name based inside the database.
        """
        stmt = select(PipelineStageDefinition).where(
            PipelineStageDefinition.pipeline_id == self.pipeline_name,
            PipelineStageDefinition.stage_id == self.stage_name
        ).first()
        result = await session.execute(stmt)
        return result.scalar() is not None

    @property
    def parameters(self) -> Dict[str, Any]:
        if not self.__parameters:
            self.__parameters = self.payload.get('common', {})
            self.__parameters.update(self.payload.get(self.stage_name, {}))

        return self.__parameters

    def get_parameter(self, key: str, default: Any = None, required: bool = False) -> Any:
        value = self.parameters.get(key)

        if required:
            if value is None:
                if default is None:
                    raise Exception(f'Parameter {key} is required.')
                else:
                    return default

        return value or default

    async def process(self, session: AsyncSession) -> Dict[str, int]:
        """This method should return the result details being shown in frontend.
            key, value will be displayed in frontend.
        """
        raise NotImplementedError('You should implement the process method.')
    
    async def update_status(self, current_status: str = None, others: Dict[str, Any] = {}, increase_run_count: bool = False, auto_commit: bool = True, force_renew_session: bool = False):
        """Update the status of the pipeline run in the database.
        Args:
            current_status (str): The current status of the pipeline run.
            others (Dict[str, Any]): Additional fields to update in the pipeline run.
            auto_commit (bool): Whether to commit the changes automatically.
        """
        for attempt in range(3):  # Retry up to 3 times
            try:
                async with get_fresh_db_session() as session:
                    record = await session.get(PipelineRunDetail, self.run_detail_id)
                    if record is None:
                        raise Exception(f"Pipeline run detail with ID {self.run_detail_id} not found.")

                    now = datetime.now(tz=None)

                    # Prepare base values for insert/update
                    base_values = {
                        'updated_by'    : None,
                        'updated_at'    : now
                    }

                    if current_status:
                        base_values['stage_status'] = current_status

                    if others:
                        base_values.update(others)

                    for key, value in base_values.items():
                        setattr(record, key, value)

                    if increase_run_count:
                        record.run_count += 1

                    if auto_commit:
                        await session.commit()
                return  # Success, exit retry loop
            except Exception as e:
                if attempt < 2 and ('connection' in str(e).lower() or 'closed' in str(e).lower()):
                    logger.warning(f"Connection error updating status (attempt {attempt + 1}/3), retrying: {e}")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff: 1s, 2s
                else:
                    raise  # Re-raise if not a connection error or out of retries

    async def handle_exception(self, ex: Exception):
        logger.error(f"Failed to process with exception: {ex}")
        traceback.print_exc()
        return await self.update_status(
            current_status=PipelineStageStatus.FAILED.value,
            others={'details': {'message': str(ex)}},
            force_renew_session=True,
        )

    async def handle_sucess(self, result: Dict[str, int]):
        if isinstance(result, dict):
            details = dict([(key, value) for key, value in result.items() if isinstance(value, (str, int))])

        await self.update_status(
            current_status=PipelineStageStatus.COMPLETED.value,
            others={'details': details, 'completed_at': datetime.now(timezone.utc)},
            force_renew_session=True,
        )

    async def run(self, session: AsyncSession) -> Tuple[bool, Optional[Exception]]:
        await self.update_status(
            current_status=PipelineStageStatus.RUNNING.value,
            others={
                'started_at': datetime.now(timezone.utc)
            },
            increase_run_count=True)

        try:
            result = await self.process(session)
            await self.handle_sucess(result)
            return True, None
        except Exception as ex:
            # Session rollback is handled by run_all_operations
            # Don't rollback here to avoid "rollback on inactive transaction" error
            await self.handle_exception(ex)
            return False, ex
    
    async def run_self_managed(self) -> Tuple[bool, Optional[Exception]]:
        """
        For handlers that manage their own sessions internally (e.g., parallel processing).
        Does NOT receive a wrapper session. Handler creates all sessions it needs.
        Use this when your handler:
        - Has long-running operations (hours)
        - Uses parallel processing with its own connection pool
        - Needs fine-grained transaction control
        """
        await self.update_status(
            current_status=PipelineStageStatus.RUNNING.value,
            others={
                'started_at': datetime.now(timezone.utc)
            },
            increase_run_count=True)

        try:
            # Call process_self_managed instead of process(session)
            result = await self.process_self_managed()
            await self.handle_sucess(result)
            return True, None
        except Exception as ex:
            await self.handle_exception(ex)
            return False, ex
    
    async def process_self_managed(self) -> Dict[str, Any]:
        """
        Override this method if your handler manages its own sessions.
        This method does NOT receive a session parameter - create your own!
        
        Example:
            async def process_self_managed(self):
                async with get_fresh_db_session() as session:
                    # Do work with your own session
                    await session.commit()
                return {"success": True}
        """
        raise NotImplementedError('You should implement either process() or process_self_managed().')
        
    @classmethod
    def send_notification_email(cls, body_text: str, body_html: str):
        settings = get_settings()
        subject = f'{cls.pipeline_name} Pipeline Notification' \
            if settings.STAGE == 'prd' else f'{cls.pipeline_name} Pipeline Notification - {settings.STAGE}'
        recipients = os.getenv('RECIPIENTS', 'monitor@kitsa.ai').split(',')

        if os.getenv('DRYRUN', 'false').lower() == 'true':
            logger.info(f'DRYRUN: Would send email to {recipients} with subject "{subject}"')
            logger.debug(f'Email body (text): {body_text}')
            logger.debug(f'Email body (html): {body_html}')
            return True
        else:
            return send_email(recipients, subject, body_text=body_text, body_html=body_html)

    @staticmethod
    async def get_pipeline_definition(session: AsyncSession, pipeline_id: str) -> Optional[PipelineDefinition]:
        """Fetch the pipeline definition by name, including its stage definitions."""
        stmt = (
            select(PipelineDefinition)
            .options(selectinload(PipelineDefinition.stage_definitions))
            .options(selectinload(PipelineDefinition.parameters).selectinload(PipelineParameter.associations))
            .where(PipelineDefinition.pipeline_id == pipeline_id)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @classmethod
    async def initialize_pipeline(
        cls, session: AsyncSession, pipeline_id: str, operations: List[str], event: dict
    ) -> Tuple[PipelineRun, List[PipelineRunDetail]]:
        """Validate the pipeline parameters and return the pipeline definition and stage definitions."""

        pipeline_definition = await cls.get_pipeline_definition(session, pipeline_id)
        pipeline_run_id = event.get('run_id')

        if pipeline_definition is None:
            body_text = f"Pipeline definition for {pipeline_id} not found."
            body_html = f"<h4>Failed to run the Operations pipeline.</h4><p>{body_text}</p>"
            cls.send_notification_email(body_text, body_html)
            logger.error(f"Pipeline definition for {pipeline_id} not found.")
            return None, None

        stage_definitions: List[PipelineStageDefinition] = pipeline_definition.stage_definitions

        if 'all' in operations:
            operations = [stage.stage_id for stage in stage_definitions]
        else:
            invalid_ops = [op for op in operations if op not in [stage.stage_id for stage in stage_definitions]]

            if invalid_ops:
                body_text = f"Invalid operation(s): {', '.join(invalid_ops)}"
                body_html = f"<h4>Failed to run the Operations pipeline.</h4><p>{body_text}</p>"
                cls.send_notification_email(body_text, body_html)
                logger.error(body_text)
                return None, None
            else:
                stage_definitions = [stage for stage in stage_definitions if stage.stage_id in operations]

        pipeline_run_details = []

        if pipeline_run_id is None:
            run_payload = defaultdict(dict)

            for parameter in pipeline_definition.parameters:
                if parameter.associations:
                    for association in parameter.associations:
                        run_payload[association.stage.stage_id][parameter.name] = parameter.default
                else:
                    run_payload['common'][parameter.name] = parameter.default

            # Create a new pipeline run entry
            pipeline_run = PipelineRun(
                pipeline_id=pipeline_id,
                pipeline_name=pipeline_id,
                status=PipelineRunStatus.INITIATED.value,
                notify_on_failure=True,
                notify_on_success=True,
                run_config={
                    'payload': run_payload
                },
                run_count=0,
                started_at=datetime.now(timezone.utc)
            )
            session.add(pipeline_run)
            await session.commit()
            pipeline_run_id = pipeline_run.id

            for stage in stage_definitions:
                stage_run_detail = PipelineRunDetail(
                    run_id=pipeline_run.id,
                    pipeline_stage_id=stage.id,
                    pipeline_stage_key=stage.stage_id,
                    pipeline_stage_name=stage.stage_name,
                    stage_status=PipelineStageStatus.PENDING.value,
                    stage_order=stage.display_order,
                    stage_run_config=run_payload.get('common', {}).copy().update(run_payload.get(stage.stage_id, {})),
                    run_count=0,
                    started_at=datetime.now(timezone.utc)
                )
                session.add(stage_run_detail)
                pipeline_run_details.append(stage_run_detail)

            await session.commit()
        else:
            pipeline_run_id = int(pipeline_run_id)
            pipeline_run = await session.get(PipelineRun, pipeline_run_id)

            if pipeline_run is None:
                body_text = f"Pipeline run with ID {pipeline_run_id} not found."
                body_html = f"<h4>Failed to run the Operations pipeline.</h4><p>{body_text}</p>"
                cls.send_notification_email(body_text, body_html)
                logger.error(f"Pipeline run with ID {pipeline_run_id} not found.")
                return None, None

            run_payload = pipeline_run.run_config.get('payload', {})
            existing_run_details = await session.execute(
                select(PipelineRunDetail)
                .where(PipelineRunDetail.run_id == pipeline_run.id)
            )
            existing_run_details = existing_run_details.scalars().all()
            existing_run_details_dictionary = {detail.pipeline_stage_key: detail for detail in existing_run_details}

            new_operations = set(operations) - {detail.pipeline_stage_key for detail in existing_run_details}
            for order, stage in enumerate(stage_definitions, start=1):
                if stage.stage_id in new_operations:
                    stage_run_detail = PipelineRunDetail(
                        run_id=pipeline_run.id,
                        pipeline_stage_id=stage.id,
                        pipeline_stage_key=stage.stage_id,
                        pipeline_stage_name=stage.stage_name,
                        stage_status=PipelineStageStatus.PENDING.value,
                        stage_order=order,
                        stage_run_config=run_payload.get('common', {}).copy().update(run_payload.get(stage.stage_id, {})),
                        run_count=0,
                        started_at=datetime.now(timezone.utc),
                        updated_at=datetime.now(timezone.utc)
                    )
                    session.add(stage_run_detail)

                    pipeline_run_details.append(stage_run_detail)
                else:
                    # Update existing run details if they are already present
                    stage_run_detail = existing_run_details_dictionary.get(stage.stage_id)
                    stage_run_detail.stage_status = PipelineStageStatus.PENDING.value
                    stage_run_detail.stage_run_config = run_payload.get('common', {}).copy().update(run_payload.get(stage.stage_id, {}))
                    # stage_run_detail.stage_order = order
                    stage_run_detail.updated_at = datetime.now(timezone.utc)

                    pipeline_run_details.append(stage_run_detail)

            pipeline_run.run_count += 1
            pipeline_run.status = PipelineRunStatus.RUNNING.value
            pipeline_run.updated_at = datetime.now(timezone.utc)

            await session.commit()

        return pipeline_run, pipeline_run_details
