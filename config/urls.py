import logging
import time

from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.http import JsonResponse, HttpResponse
from django.db import connection, DatabaseError
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)


def database_status():
    started = time.perf_counter()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        connected = True
    except DatabaseError as exc:
        logger.warning("Database unavailable: %s", type(exc).__name__)
        connected = False

    latency = round((time.perf_counter() - started) * 1000, 2)
    return connected, latency


@never_cache
@require_safe
def healthz(request):
    return JsonResponse({"status": "ok"})


@never_cache
@require_safe
def readyz(request):
    connected, _ = database_status()
    return JsonResponse(
        {
            "status": "ok" if connected else "unavailable",
            "database": "connected" if connected else "unavailable",
        },
        status=200 if connected else 503,
    )


@never_cache
@require_safe
def status_dashboard(request):
    connected, latency_ms = database_status()
    db_status = "connected" if connected else "unavailable"
    http_status = 200 if connected else 503

    html_content = f"""
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="utf-8">
        <title>System Status | MAI Appeals Center</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }}
            .card {{ background: #1e293b; border-radius: 12px; padding: 32px; width: 440px; box-shadow: 0 10px 25px rgba(0,0,0,0.3); border: 1px solid #334155; }}
            .header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px; }}
            .badge {{ background: #059669; color: #ecfdf5; padding: 4px 10px; border-radius: 20px; font-size: 13px; font-weight: 600; display: inline-flex; align-items: center; gap: 6px; }}
            .badge.err {{ background: #dc2626; }}
            .dot {{ width: 8px; height: 8px; background: #34d399; border-radius: 50%; }}
            .row {{ display: flex; justify-content: space-between; padding: 12px 0; border-bottom: 1px solid #334155; font-size: 14px; }}
            .val {{ font-weight: 600; color: #38bdf8; }}
        </style>
    </head>
    <body>
        <div class="card">
            <div class="header">
                <h2 style="margin: 0; font-size: 18px;">МАИ • Кафедра 317</h2>
                <span class="badge {'err' if http_status != 200 else ''}">
                    <span class="dot" style="background: {'#f87171' if http_status != 200 else '#34d399'}"></span>
                    {'OPERATIONAL' if http_status == 200 else 'DEGRADED'}
                </span>
            </div>
            <div class="row"><span>Django Core</span><span class="val">Running</span></div>
            <div class="row"><span>Database</span><span class="val" style="color: {'#34d399' if http_status == 200 else '#f87171'}">{db_status}</span></div>
            <div class="row"><span>Response Latency</span><span class="val">{latency_ms} ms</span></div>
            <div class="row" style="border: none;"><span>Static Assets Engine</span><span class="val">WhiteNoise</span></div>
        </div>
    </body>
    </html>
    """
    return HttpResponse(html_content, status=http_status)



urlpatterns = [
    path("", RedirectView.as_view(url="/tickets-center/", permanent=False)),
    path("healthz/", healthz, name="healthz"),
    path("readyz/", readyz, name="readyz"),
    path("status/", status_dashboard, name="status_dashboard"),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("accounts.urls")),
    path("", include("appeals.urls")),
]
