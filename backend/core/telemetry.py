"""OpenTelemetry + Azure Monitor telemetry setup."""

import logging
import os

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

logger = logging.getLogger(__name__)

_initialized = False


def setup_telemetry() -> None:
    """Initialize OpenTelemetry with Azure Monitor exporter."""
    global _initialized
    if _initialized:
        return

    conn_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    if not conn_string:
        logger.warning(
            "APPLICATIONINSIGHTS_CONNECTION_STRING not set — telemetry disabled"
        )
        _initialized = True
        return

    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=conn_string)
        logger.info("Azure Monitor telemetry configured")
    except ImportError:
        logger.warning(
            "azure-monitor-opentelemetry not installed — falling back to console exporter"
        )
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter

        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)

    _initialized = True


def get_tracer(name: str = "devops-incident-swarm") -> trace.Tracer:
    """Get an OpenTelemetry tracer."""
    setup_telemetry()
    return trace.get_tracer(name)
