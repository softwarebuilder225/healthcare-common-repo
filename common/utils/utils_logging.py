"""
Centralized logging configuration for all Kitsa applications.

This module provides a unified logging setup that automatically adjusts
based on the environment (local vs server).

Quick Start:
    # In your main file (app.py, handler.py, etc.)
    from common.utils.utils_logging import setup_logging
    setup_logging()
    
    # In any module - no need to define logger manually!
    from common.utils.utils_logging import logger
    
    logger.debug("This only shows locally")
    logger.info("This shows everywhere")

Usage Patterns:
    # Pattern 1: Use the global logger (most common)
    from common.utils.utils_logging import logger
    logger.debug("Debug info")
    
    # Pattern 2: Get a named logger for specific modules
    from common.utils.utils_logging import get_logger
    logger = get_logger(__name__)
    
    # Pattern 3: Structured request tracing
    from common.utils.utils_logging import logger, trace_request
    trace_request(logger, "API Call", user_id=123, endpoint="/send-message")

Environment Variables:
    RUN_LOCAL: Set to 'true' for local development (enables DEBUG)
    LOG_LEVEL: Override default log level (DEBUG, INFO, WARNING, ERROR)
    STAGE: Deployment stage (dev/staging/prod)
"""
import logging
import os
from typing import Optional, Any


# Global logger instance - can be imported and used directly
logger = logging.getLogger('kitsa')


def setup_logging(
    log_level: Optional[str] = None,
    force_debug: bool = False,
    module_name: str = 'kitsa'
) -> logging.Logger:
    """
    Configure logging based on environment.
    
    This should be called once at application startup (in main/handler entry point).
    After calling this, you can import and use the global `logger` anywhere.
    
    Args:
        log_level: Override log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        force_debug: Force debug mode regardless of environment
        module_name: Root module name for the logger (default: 'kitsa')
    
    Returns:
        Configured logger instance
    
    Environment Variables:
        RUN_LOCAL: Set to 'true' for local development (enables DEBUG)
        LOG_LEVEL: Override default log level
        STAGE: Deployment stage (dev/staging/prod)
    
    Example:
        # In your main application file
        from common.utils.utils_logging import setup_logging, logger
        
        setup_logging()
        logger.info("Application started")
        
        # In any other module
        from common.utils.utils_logging import logger
        logger.debug("Processing request...")
    """
    global logger
    
    # Determine environment
    is_local = os.environ.get('RUN_LOCAL', 'False').lower() == 'true'
    stage = os.environ.get('STAGE', 'dev')
    env_log_level = os.environ.get('LOG_LEVEL', '').upper()
    
    # Determine log level with priority: force_debug > log_level param > env var > environment
    if force_debug:
        level = logging.DEBUG
    elif log_level:
        level = getattr(logging, log_level.upper(), logging.INFO)
    elif env_log_level and hasattr(logging, env_log_level):
        level = getattr(logging, env_log_level)
    elif is_local:
        level = logging.DEBUG
    elif stage == 'prod':
        level = logging.WARNING
    else:
        level = logging.INFO
    
    # Configure root logger
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        force=True  # Override existing configuration
    )
    
    # Configure the global logger
    logger = logging.getLogger(module_name)
    logger.setLevel(level)
    
    # Fine-tune specific loggers
    if is_local or force_debug or level == logging.DEBUG:
        
        # Quiet down noisy third-party libraries
        _quiet_third_party_loggers(logging.WARNING)
        
        # Keep Pydantic AI at INFO for useful insights
        logging.getLogger('pydantic_ai').setLevel(logging.INFO)
    else:
        # Server: Keep third-party libraries very quiet
        _quiet_third_party_loggers(logging.ERROR)
    
    env_desc = 'LOCAL' if is_local else f'{stage.upper()}'
    logger.info(f"🔍 Logging configured: {logging.getLevelName(level)} mode ({env_desc})")
    
    return logger


def _quiet_third_party_loggers(level: int) -> None:
    """Reduce noise from third-party libraries."""
    noisy_loggers = [
        'botocore',
        'boto3',
        'paramiko',
        'sqlalchemy.engine',
        'sqlalchemy.pool',
        'urllib3',
        'requests',
        's3transfer',
        'aiobotocore',
        'PIL',  # Pillow image library
        'PIL.Image',
        'PIL.PngImagePlugin',
        'PIL.JpegImagePlugin',
    ]
    
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(level)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the given name.
    
    Use this if you want module-specific loggers (shows module name in logs).
    Most of the time, you can just use the global `logger` import instead.
    
    Args:
        name: Logger name (typically __name__)
    
    Returns:
        Configured logger instance
    
    Example:
        from common.utils.utils_logging import get_logger
        
        logger = get_logger(__name__)
        logger.debug("Module-specific debug info")
    """
    return logging.getLogger(name)


def trace_request(
    logger_instance: logging.Logger,
    stage: str,
    **kwargs: Any
) -> None:
    """
    Log request flow with structured data (debug level only).
    
    This is a convenience function for tracing request flow through your application.
    It only logs if DEBUG level is enabled, so it won't add overhead in production.
    
    Args:
        logger_instance: Logger instance to use
        stage: Stage name (e.g., "Handler Entry", "Agent Call", "DB Query")
        **kwargs: Additional context to log as key=value pairs
    
    Example:
        from common.utils.utils_logging import logger, trace_request
        
        trace_request(logger, "Handler Entry",
                     conversation_id=41,
                     user_id=1,
                     message_length=len(message))
        
        trace_request(logger, "Agent Call",
                     agent_type="full_protocol_objectives_endpoints",
                     model="gpt-4o",
                     tokens=1500)
        
        trace_request(logger, "DB Query",
                     table="conversations",
                     operation="SELECT",
                     rows=10)
    
    Output:
        2025-10-24 19:00:00 - kitsa - DEBUG - 🔍 [Handler Entry] conversation_id=41 | user_id=1 | message_length=150
    """
    if logger_instance.isEnabledFor(logging.DEBUG):
        context = " | ".join(f"{k}={v}" for k, v in kwargs.items())
        logger_instance.debug(f"🔍 [{stage}] {context}")


def trace_function_call(
    logger_instance: logging.Logger,
    func_name: str,
    **kwargs: Any
) -> None:
    """
    Log function entry with parameters (debug level only).
    
    Convenience function for tracing function calls with their parameters.
    
    Args:
        logger_instance: Logger instance to use
        func_name: Function name
        **kwargs: Function parameters to log
    
    Example:
        from common.utils.utils_logging import logger, trace_function_call
        
        def send_message(conversation_id: int, message: str):
            trace_function_call(logger, "send_message",
                              conversation_id=conversation_id,
                              message_length=len(message))
            # ... function body ...
    
    Output:
        2025-10-24 19:00:00 - kitsa - DEBUG - 🔍 CALL send_message(conversation_id=41, message_length=150)
    """
    if logger_instance.isEnabledFor(logging.DEBUG):
        params = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        logger_instance.debug(f"🔍 CALL {func_name}({params})")


def debug_var(
    logger_instance: logging.Logger,
    var_name: str,
    var_value: Any,
    truncate: Optional[int] = 200
) -> None:
    """
    Log variable value for debugging (debug level only).
    
    Convenience function for inspecting variable values during debugging.
    Automatically truncates long values to prevent log spam.
    
    Args:
        logger_instance: Logger instance to use
        var_name: Variable name
        var_value: Variable value
        truncate: Maximum length of value to log (None = no truncation)
    
    Example:
        from common.utils.utils_logging import logger, debug_var
        
        response = await agent.run(message)
        debug_var(logger, "response", response)
    
    Output:
        2025-10-24 19:00:00 - kitsa - DEBUG - 🔍 VAR response = {'message': 'HbA1c is more accepted...', 'questions': [...]}
    """
    if logger_instance.isEnabledFor(logging.DEBUG):
        value_str = str(var_value)
        if truncate and len(value_str) > truncate:
            value_str = f"{value_str[:truncate]}... (truncated, length={len(value_str)})"
        logger_instance.debug(f"🔍 VAR {var_name} = {value_str}")


# Convenience function to check if debug logging is enabled
def is_debug_enabled() -> bool:
    """
    Check if debug logging is currently enabled.
    
    Use this to avoid expensive operations that are only needed for debugging.
    
    Returns:
        True if DEBUG level is enabled
    
    Example:
        from common.utils.utils_logging import logger, is_debug_enabled
        
        if is_debug_enabled():
            # Only compute expensive debug info if needed
            detailed_info = compute_expensive_debug_info()
            logger.debug(f"Detailed info: {detailed_info}")
    """
    return logger.isEnabledFor(logging.DEBUG)


def log_agent_result(
    logger_instance: logging.Logger,
    result: Any,
    conversation_id: Optional[int] = None,
    include_tool_details: bool = True,
    include_full_trace: bool = False
) -> None:
    """
    Log Pydantic AI agent result with tool calls and usage metrics.
    
    This is a convenience function for logging agent execution details using
    Pydantic AI's built-in result.all_messages() and result.usage().
    
    Automatically adjusts logging level:
    - Tool calls: DEBUG only (local development)
    - Usage metrics: INFO (always logged)
    
    Args:
        logger_instance: Logger instance to use
        result: Pydantic AI RunResult object
        conversation_id: Optional conversation ID for context
        include_tool_details: Log tool calls and returns (DEBUG only)
        include_full_trace: Log complete message trace including prompts (DEBUG only)
    
    Example:
        from common.utils.utils_logging import logger, log_agent_result
        
        result = await agent.run(message, deps=deps)
        log_agent_result(logger, result, conversation_id=41)
        
        # With full trace for deep debugging:
        log_agent_result(logger, result, conversation_id=41, include_full_trace=True)
    
    Output (DEBUG mode):
        2025-10-24 19:00:00 - kitsa - DEBUG - 🔧 Tool called: get_approved_trials with args: {'deliverable_id': 123}
        2025-10-24 19:00:00 - kitsa - DEBUG - ✅ Tool returned: [{'trial_id': 'NCT123', ...}] (5 items)
        2025-10-24 19:00:00 - kitsa - INFO - 📊 Agent run [conv: 41] - 1,250 tokens (850↓ 400↑)
    
    Output (INFO mode):
        2025-10-24 19:00:00 - kitsa - INFO - 📊 Agent run [conv: 41] - 1,250 tokens (850↓ 400↑)
    """
    try:
        # Import here to avoid circular dependency
        from pydantic_ai.messages import ModelRequest, ModelResponse, ToolCallPart, ToolReturnPart
        
        conv_prefix = f"[conv: {conversation_id}] " if conversation_id else ""
        
        # Log tool calls if DEBUG enabled and requested
        if logger_instance.isEnabledFor(logging.DEBUG) and include_tool_details:
            messages = result.new_messages() if hasattr(result, 'new_messages') else []
            
            if include_full_trace:
                # Full trace with all message details
                logger_instance.debug(f"🤖 {conv_prefix}AGENT EXECUTION TRACE:")
                for i, msg in enumerate(messages, 1):
                    if isinstance(msg, ModelRequest):
                        logger_instance.debug(f"  📤 Request #{i}")
                    elif isinstance(msg, ModelResponse):
                        logger_instance.debug(f"  📥 Response #{i} - {msg.usage.input_tokens}↓ {msg.usage.output_tokens}↑ tokens")
                        for part in msg.parts:
                            if isinstance(part, ToolCallPart):
                                logger_instance.debug(f"    🔧 Tool Call: {part.tool_name}({part.args})")
                            elif isinstance(part, ToolReturnPart):
                                content_preview = str(part.content)[:100]
                                if len(str(part.content)) > 100:
                                    content_preview += "..."
                                logger_instance.debug(f"    ✅ Tool Return [{part.tool_name}]: {content_preview}")
            else:
                # Simple tool call logging
                tool_calls = []
                for msg in messages:
                    if isinstance(msg, ModelResponse):
                        for part in msg.parts:
                            if isinstance(part, ToolCallPart):
                                args_str = str(part.args) if part.args else "{}"
                                if len(args_str) > 100:
                                    args_str = args_str[:97] + "..."
                                logger_instance.debug(f"🔧 {conv_prefix}Tool: {part.tool_name}({args_str})")
                                tool_calls.append(part.tool_name)
                
                if tool_calls:
                    logger_instance.debug(f"🔧 {conv_prefix}Tools used: {', '.join(tool_calls)}")
        
        # Always log usage metrics at INFO level
        if hasattr(result, 'usage'):
            usage = result.usage()
            logger_instance.info(
                f"📊 {conv_prefix}Agent run - {usage.total_tokens:,} tokens "
                f"({usage.input_tokens:,}↓ {usage.output_tokens:,}↑)"
            )
        
    except Exception as e:
        # Don't let logging failures break the application
        logger_instance.warning(f"Failed to log agent result: {e}")


def log_agent_usage(
    logger_instance: logging.Logger,
    result: Any,
    conversation_id: Optional[int] = None,
    duration_ms: Optional[float] = None
) -> dict:
    """
    Log agent usage metrics and return structured metrics dict.
    
    Simpler alternative to log_agent_result() that focuses on metrics only.
    Returns metrics dict that can be stored or sent to monitoring systems.
    
    Args:
        logger_instance: Logger instance to use
        result: Pydantic AI RunResult object
        conversation_id: Optional conversation ID for context
        duration_ms: Optional execution duration in milliseconds
    
    Returns:
        Dictionary with usage metrics
    
    Example:
        from common.utils.utils_logging import logger, log_agent_usage
        import time
        
        start = time.time()
        result = await agent.run(message, deps=deps)
        duration_ms = (time.time() - start) * 1000
        
        metrics = log_agent_usage(logger, result, conversation_id=41, duration_ms=duration_ms)
        # metrics = {
        #     'conversation_id': 41,
        #     'input_tokens': 850,
        #     'output_tokens': 400,
        #     'total_tokens': 1250,
        #     'duration_ms': 1234.56
        # }
    """
    try:
        usage = result.usage() if hasattr(result, 'usage') else None
        
        metrics = {
            'conversation_id': conversation_id,
            'input_tokens': usage.input_tokens if usage else 0,
            'output_tokens': usage.output_tokens if usage else 0,
            'total_tokens': usage.total_tokens if usage else 0,
        }
        
        if duration_ms is not None:
            metrics['duration_ms'] = round(duration_ms, 2)
        
        # Log metrics
        conv_prefix = f"[conv: {conversation_id}] " if conversation_id else ""
        duration_str = f" in {duration_ms:.0f}ms" if duration_ms else ""
        
        logger_instance.info(
            f"📊 {conv_prefix}Agent: {metrics['total_tokens']:,} tokens "
            f"({metrics['input_tokens']:,}↓ {metrics['output_tokens']:,}↑){duration_str}"
        )
        
        return metrics
        
    except Exception as e:
        logger_instance.warning(f"Failed to log agent usage: {e}")
        return {}
