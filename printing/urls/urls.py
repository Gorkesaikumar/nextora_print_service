"""URL routes for Nextora POS printing integration."""

from django.urls import path
from printing.views import (
    admin_settings_view,
    dashboard_view,
    print_history_view,
    print_invoice_view,
    reprint_job_view,
)

urlpatterns = [
    path("print", print_invoice_view, name="print_invoice"),
    path("history", print_history_view, name="print_history"),
    path("reprint/<str:job_id>", reprint_job_view, name="reprint_job"),
    path("dashboard", dashboard_view, name="print_dashboard"),
    path("settings", admin_settings_view, name="print_settings"),
    path("api/printing/print", print_invoice_view, name="api_print_invoice"),
    path("api/printing/history", print_history_view, name="api_print_history"),
    path("api/printing/reprint/<str:job_id>", reprint_job_view, name="api_reprint_job"),
    path("api/printing/dashboard", dashboard_view, name="api_print_dashboard"),
    path("api/printing/settings", admin_settings_view, name="api_print_settings"),
]
