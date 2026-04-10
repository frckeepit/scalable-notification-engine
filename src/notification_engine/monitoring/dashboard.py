"""SSE dashboard endpoint for real-time metrics streaming."""

from __future__ import annotations

import asyncio
import json

from notification_engine.monitoring.metrics import MetricsCollector

DASHBOARD_HTML = """<!DOCTYPE html>
<html>
<head><title>Notification Engine Dashboard</title>
<style>
body { font-family: monospace; background: #1a1a2e; color: #e0e0e0; padding: 20px; }
h1 { color: #0f3460; }
.metric { display: inline-block; margin: 10px; padding: 15px; background: #16213e;
           border-radius: 8px; min-width: 150px; text-align: center; }
.metric .value { font-size: 2em; color: #0f3460; }
.metric .label { font-size: 0.9em; color: #999; }
.provider { margin: 5px 0; padding: 8px; background: #0f3460; border-radius: 4px; }
</style></head>
<body>
<h1>Notification Engine - Live Dashboard</h1>
<div id="metrics"></div>
<script>
const es = new EventSource('/dashboard/stream');
es.onmessage = function(e) {
    const d = JSON.parse(e.data);
    let html = '<div class="metric"><div class="value">' + d.total_sent + '</div><div class="label">Sent</div></div>';
    html += '<div class="metric"><div class="value">' + d.total_failed + '</div><div class="label">Failed</div></div>';
    html += '<div class="metric"><div class="value">' + d.tokens_invalidated + '</div><div class="label">Tokens Invalidated</div></div>';
    if (d.latency.p50 !== null) {
        html += '<div class="metric"><div class="value">' + Math.round(d.latency.p50) + 'ms</div><div class="label">p50</div></div>';
        html += '<div class="metric"><div class="value">' + Math.round(d.latency.p95) + 'ms</div><div class="label">p95</div></div>';
    }
    if (d.by_provider) {
        html += '<h3>By Provider</h3>';
        for (const [name, counts] of Object.entries(d.by_provider)) {
            html += '<div class="provider">' + name + ': ' + counts.sent + ' sent, ' + counts.failed + ' failed</div>';
        }
    }
    document.getElementById('metrics').innerHTML = html;
};
</script></body></html>"""


def create_dashboard_routes(metrics: MetricsCollector):
    """Create FastAPI routes for the SSE dashboard."""
    from fastapi import APIRouter
    from fastapi.responses import HTMLResponse
    from sse_starlette.sse import EventSourceResponse

    router = APIRouter()

    @router.get("/dashboard", response_class=HTMLResponse)
    async def dashboard_page():
        return DASHBOARD_HTML

    @router.get("/dashboard/stream")
    async def dashboard_stream():
        async def event_generator():
            while True:
                snapshot = metrics.snapshot()
                yield {"data": json.dumps(snapshot)}
                await asyncio.sleep(2)

        return EventSourceResponse(event_generator())

    return router
