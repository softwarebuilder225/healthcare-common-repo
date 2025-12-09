import logging
from fastapi import HTTPException, status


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
