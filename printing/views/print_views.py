"""Django views for Nextora POS printing integration."""

import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from printing.models import PrinterAdminSetting
from printing.serializers import PrintJobSerializer
from printing.services import (
    PrintHistoryService,
    PrintService,
    PrinterStatusService,
)


@csrf_exempt
@require_http_methods(["POST"])
def print_invoice_view(request):
    """POST endpoint to request receipt printing from POS invoice payload."""
    try:
        body = json.loads(request.body.decode("utf-8")) if request.body else {}
    except Exception:
        return JsonResponse({"error": "Invalid JSON request body"}, status=400)

    invoice_data = body.get("invoice_data") or body
    restaurant_data = body.get("restaurant")
    printer_profile = body.get("printer_profile")

    service = PrintService()
    job = service.print_invoice(
        invoice_data=invoice_data,
        restaurant_data=restaurant_data,
        printer_profile=printer_profile,
    )

    return JsonResponse(
        {
            "success": job.status in ("QUEUED", "PRINTED", "PENDING"),
            "job": PrintJobSerializer.serialize(job),
        },
        status=200 if job.status != "FAILED" else 500,
    )


@require_http_methods(["GET"])
def print_history_view(request):
    """GET endpoint to list historical print jobs."""
    invoice_id = request.GET.get("invoice_id")
    status = request.GET.get("status")
    limit = int(request.GET.get("limit", 100))

    jobs = PrintHistoryService.list_history(invoice_id=invoice_id, status=status, limit=limit)
    return JsonResponse({"jobs": [PrintJobSerializer.serialize(j) for j in jobs]}, status=200)


@csrf_exempt
@require_http_methods(["POST"])
def reprint_job_view(request, job_id: str):
    """POST endpoint to reprint an existing print job."""
    try:
        job = PrintHistoryService.reprint_job(job_id)
        return JsonResponse(
            {
                "success": job.status in ("QUEUED", "PRINTED", "PENDING"),
                "job": PrintJobSerializer.serialize(job),
            },
            status=200,
        )
    except Exception as e:
        return JsonResponse({"error": str(e), "success": False}, status=404)


@require_http_methods(["GET"])
def dashboard_view(request):
    """GET endpoint to inspect printer status and metrics for dashboard."""
    service = PrinterStatusService()
    st = service.get_dashboard_status()
    return JsonResponse(st, status=200)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def admin_settings_view(request):
    """GET/POST endpoint to manage admin printing configuration."""
    st = PrinterAdminSetting.get_settings()

    if request.method == "POST":
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except Exception:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        if "enable_printing" in body:
            st.enable_printing = bool(body["enable_printing"])
        if "receipt_width" in body:
            st.receipt_width = int(body["receipt_width"])
        if "default_printer_profile" in body:
            st.default_printer_profile = str(body["default_printer_profile"])
        if "auto_print" in body:
            st.auto_print = bool(body["auto_print"])
        if "reprint_allowed" in body:
            st.reprint_allowed = bool(body["reprint_allowed"])
        if "max_copies" in body:
            st.max_copies = int(body["max_copies"])
        st.save()

    return JsonResponse(
        {
            "enable_printing": st.enable_printing,
            "receipt_width": st.receipt_width,
            "default_printer_profile": st.default_printer_profile,
            "auto_print": st.auto_print,
            "reprint_allowed": st.reprint_allowed,
            "max_copies": st.max_copies,
            "timeout_seconds": st.timeout_seconds,
        },
        status=200,
    )
