"""
OpenTelemetry instrumentation setup for ArchiveBox Django application.

This module provides comprehensive observability setup including:
- Distributed tracing with OTLP exporter
- Metrics collection with Prometheus-compatible format
- Structured logging with trace correlation
- Auto-instrumentation for Django, requests, and database operations
"""

import logging
import os
from typing import Optional, Tuple

from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.django import DjangoInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, SERVICE_VERSION, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


# Global variables to store instrumentation instances
_tracer: Optional[trace.Tracer] = None
_meter: Optional[metrics.Meter] = None
_logger: Optional[logging.Logger] = None
_instrumentation_setup: bool = False


def get_resource(service_name: str = "archivebox", service_version: str = "0.8.6rc3") -> Resource:
    """
    Create OpenTelemetry resource with service attributes.
    
    Args:
        service_name: Name of the service
        service_version: Version of the service
        
    Returns:
        OpenTelemetry Resource instance
    """
    return Resource(attributes={
        SERVICE_NAME: service_name,
        SERVICE_VERSION: service_version,
        "service.instance.id": os.environ.get("HOSTNAME", "unknown"),
        "deployment.environment": os.environ.get("ENVIRONMENT", "development"),
    })


def get_otlp_endpoint() -> str:
    """
    Get OTLP endpoint from environment variables.
    
    Returns:
        OTLP endpoint URL
    """
    return os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")


def get_otlp_headers() -> dict:
    """
    Get OTLP headers from environment variables.
    
    Returns:
        Dictionary of headers for OTLP exporter
    """
    headers = {}
    
    # Add bearer token if available
    bearer_token = os.environ.get("OTEL_EXPORTER_OTLP_BEARER_TOKEN")
    if bearer_token:
        headers["authorization"] = f"Bearer {bearer_token}"
    
    return headers


def setup_tracing(resource: Resource, otlp_endpoint: str, headers: dict) -> trace.Tracer:
    """
    Set up OpenTelemetry tracing.

    Args:
        resource: OpenTelemetry resource with service attributes
        otlp_endpoint: Endpoint for the OTLP trace exporter
        headers: Headers for the OTLP exporter

    Returns:
        An OpenTelemetry Tracer instance
    """
    trace_provider = TracerProvider(resource=resource)
    otlp_exporter = OTLPSpanExporter(
        endpoint=otlp_endpoint,
        headers=headers
    )
    otlp_processor = BatchSpanProcessor(otlp_exporter)
    trace_provider.add_span_processor(otlp_processor)
    trace.set_tracer_provider(trace_provider)
    return trace.get_tracer(__name__)


def setup_metrics(resource: Resource, otlp_endpoint: str, headers: dict) -> metrics.Meter:
    """
    Set up OpenTelemetry metrics.

    Args:
        resource: OpenTelemetry resource with service attributes
        otlp_endpoint: Endpoint for the OTLP metric exporter
        headers: Headers for the OTLP exporter

    Returns:
        An OpenTelemetry Meter instance
    """
    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(
            endpoint=otlp_endpoint,
            headers=headers
        )
    )
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[metric_reader]))
    return metrics.get_meter(__name__)


def setup_logging(resource: Resource, otlp_endpoint: str, headers: dict) -> logging.Logger:
    """
    Set up OpenTelemetry logging.

    Args:
        resource: OpenTelemetry resource with service attributes
        otlp_endpoint: Endpoint for the OTLP log exporter
        headers: Headers for the OTLP exporter

    Returns:
        A configured logger
    """
    logger_provider = LoggerProvider(resource=resource)
    set_logger_provider(logger_provider)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(
                endpoint=otlp_endpoint,
                headers=headers
            )
        )
    )

    # Add OpenTelemetry logging handler to root logger
    handler = LoggingHandler(level=logging.NOTSET, logger_provider=logger_provider)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)

    # Instrument logging to add trace context
    LoggingInstrumentor().instrument(set_logging_format=True)

    return logging.getLogger(__name__)


def setup_auto_instrumentation():
    """
    Set up automatic instrumentation for Django and related libraries.
    """
    # Instrument Django
    DjangoInstrumentor().instrument()

    # Instrument requests library
    RequestsInstrumentor().instrument()

    # Instrument SQLite3 (ArchiveBox's primary database)
    try:
        from opentelemetry.instrumentation.sqlite3 import SQLite3Instrumentor
        SQLite3Instrumentor().instrument()
    except ImportError:
        pass  # sqlite3 instrumentation not available

    # Instrument PostgreSQL if psycopg2 is available
    try:
        import psycopg2  # noqa
        Psycopg2Instrumentor().instrument()
    except ImportError:
        pass  # psycopg2 not available, skip instrumentation


def setup_instrumentation(
    service_name: str = "archivebox",
    service_version: str = "0.8.6rc3"
) -> Tuple[logging.Logger, trace.Tracer, metrics.Meter]:
    """
    Set up comprehensive OpenTelemetry instrumentation for ArchiveBox.

    Args:
        service_name: Name of the service
        service_version: Version of the service

    Returns:
        Tuple containing (logger, tracer, meter) instances
    """
    global _tracer, _meter, _logger, _instrumentation_setup
    
    # Return existing instances if already set up
    if _instrumentation_setup and _tracer and _meter and _logger:
        return _logger, _tracer, _meter

    # Create resource
    resource = get_resource(service_name, service_version)
    
    # Get OTLP configuration
    otlp_endpoint = get_otlp_endpoint()
    headers = get_otlp_headers()

    # Set up tracing, metrics, and logging
    _tracer = setup_tracing(resource, otlp_endpoint, headers)
    _meter = setup_metrics(resource, otlp_endpoint, headers)
    _logger = setup_logging(resource, otlp_endpoint, headers)

    # Set up auto-instrumentation
    setup_auto_instrumentation()

    _instrumentation_setup = True
    
    return _logger, _tracer, _meter


def get_tracer() -> Optional[trace.Tracer]:
    """Get the global tracer instance."""
    return _tracer


def get_meter() -> Optional[metrics.Meter]:
    """Get the global meter instance."""
    return _meter


def get_logger() -> Optional[logging.Logger]:
    """Get the global logger instance."""
    return _logger


def is_instrumentation_enabled() -> bool:
    """Check if OpenTelemetry instrumentation is enabled."""
    return os.environ.get("OTEL_SDK_DISABLED", "false").lower() != "true"
