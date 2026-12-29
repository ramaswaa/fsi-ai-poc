"""OpenTelemetry setup. Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set; the API calls are no-ops otherwise.

Spans carry states, counts, ids, tokens and cost. Never question text, answers or clause text: those can
hold personal data, and traces are kept with looser controls than the audit log.
"""

from __future__ import annotations

import os

from opentelemetry import trace

tracer = trace.get_tracer("larkspur")


def setup(app=None, service_name: str = "larkspur-assistant") -> bool:
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return False
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({
        "service.name": service_name,
        "deployment.environment": os.environ.get("LARKSPUR_ENV", "local"),
    }))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    if app is not None:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        FastAPIInstrumentor.instrument_app(app, excluded_urls="healthz")
    return True
