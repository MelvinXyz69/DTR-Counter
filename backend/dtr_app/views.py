import csv
import json
import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import StringIO

from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone

from .models import DTRRecord


def _parse_decimal(value, field_name):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValueError(f"{field_name} must be a valid number.")


def _payload_from_request(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        raise ValueError("Invalid JSON payload.")


def _normalize_text(value):
    if value is None:
        return ""
    return str(value).strip()


def _normalize_key(value):
    normalized = re.sub(r"[^a-z0-9]+", "_", _normalize_text(value).lower())
    return normalized.strip("_")


def _pick_value(row, aliases):
    for alias in aliases:
        if alias in row and _normalize_text(row[alias]):
            return row[alias]
    return None


def _normalize_time_text(value):
    raw = _normalize_text(value)
    if re.fullmatch(r"\d{1,2}:\d{3,4}", raw):
        hour, minutes = raw.split(":", 1)
        raw = f"{hour}:{minutes[:2]}"
    return raw


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    raw = _normalize_text(value)
    if not raw:
        raise ValueError("work_date is required.")

    current_year = timezone.localdate().year
    for date_format in (
        "%Y-%m-%d",
        "%m/%d/%Y",
        "%m/%d/%y",
        "%d/%m/%Y",
        "%b %d",
        "%B %d",
    ):
        try:
            parsed = datetime.strptime(raw, date_format).date()
            if "%Y" not in date_format and "%y" not in date_format:
                parsed = parsed.replace(year=current_year)
            return parsed.isoformat()
        except ValueError:
            continue

    raise ValueError(f"Unsupported date format: {raw}")


def _parse_time(value, field_name, assume_pm=False):
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    if isinstance(value, time):
        return value.strftime("%H:%M")

    raw = _normalize_time_text(value)
    if not raw:
        raise ValueError(f"{field_name} is required.")

    for time_format in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p"):
        try:
            parsed = datetime.strptime(raw.upper(), time_format)
            if assume_pm and "%p" not in time_format and parsed.hour < 12:
                parsed = parsed.replace(hour=(parsed.hour % 12) + 12)
            return parsed.strftime("%H:%M")
        except ValueError:
            continue

    raise ValueError(f"Unsupported time format for {field_name}: {raw}")


def _row_to_payload(row, fallback_accredited_hours):
    normalized = {_normalize_key(key): value for key, value in row.items()}

    date_value = _pick_value(
        normalized,
        [
            "work_date",
            "date",
            "workday",
            "day",
            "days",
            "attendance_date",
        ],
    )
    time_in_value = _pick_value(
        normalized,
        [
            "time_in",
            "timein",
            "in",
            "clock_in",
            "am_in",
            "morning_in",
            "arrival",
            "first_in",
            "1st_in",
            "in_time",
            "login",
        ],
    )
    time_out_value = _pick_value(
        normalized,
        [
            "time_out",
            "timeout",
            "out",
            "clock_out",
            "pm_out",
            "afternoon_out",
            "departure",
            "first_out",
            "1st_out",
            "out_time",
            "logout",
        ],
    )
    accredited_value = _pick_value(
        normalized,
        [
            "accredited_hours",
            "accredited",
            "credit_hours",
            "credited_hours",
            "accreditation",
        ],
    ) or fallback_accredited_hours
    notes_value = _pick_value(
        normalized,
        [
            "notes",
            "note",
            "remark",
            "remarks",
            "comment",
            "comments",
        ],
    ) or ""

    return {
        "work_date": _parse_date(date_value),
        "time_in": _parse_time(time_in_value, "time_in"),
        "time_out": _parse_time(time_out_value, "time_out", assume_pm=True),
        "accredited_hours": _parse_decimal(accredited_value, "accredited_hours"),
        "notes": _normalize_text(notes_value),
    }


def _load_spreadsheet_rows(uploaded_file):
    try:
        from openpyxl import load_workbook
    except ImportError as error:
        raise ValueError("Excel import requires openpyxl to be installed.") from error

    workbook = load_workbook(uploaded_file, data_only=True, read_only=True)
    worksheet = workbook.active
    rows = list(worksheet.iter_rows(values_only=True))
    if not rows:
        return []

    headers = [_normalize_text(value) for value in rows[0]]
    parsed_rows = []
    for values in rows[1:]:
        if not any(value not in (None, "") for value in values):
            continue
        parsed_rows.append(dict(zip(headers, values)))
    return parsed_rows


def _load_text_rows(uploaded_file):
    content = uploaded_file.read().decode("utf-8-sig")
    lines = [line.rstrip() for line in content.splitlines()]
    meaningful_lines = [line for line in lines if line.strip()]

    if meaningful_lines:
        first_line = meaningful_lines[0].lower()
        if "time in" in first_line and "days" in first_line:
            parsed_rows = []
            for raw_line in meaningful_lines[1:]:
                parts = [part.strip() for part in re.split(r"\t+|\s{2,}", raw_line) if part.strip()]
                if len(parts) < 3:
                    continue
                parsed_rows.append(
                    {
                        "time_in": parts[0],
                        "time_out": parts[1],
                        "days": " ".join(parts[2:]),
                    }
                )
            if parsed_rows:
                return parsed_rows

    sample = content[:1024]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(StringIO(content), dialect=dialect)
    return [row for row in reader if row]


def _load_uploaded_rows(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".xlsx"):
        return _load_spreadsheet_rows(uploaded_file)
    if name.endswith(".csv") or name.endswith(".txt"):
        return _load_text_rows(uploaded_file)
    raise ValueError("Unsupported file type. Upload .xlsx, .csv, or .txt.")


def _build_entry(entry, payload):
    entry.work_date = payload["work_date"]
    entry.time_in = payload["time_in"]
    entry.time_out = payload["time_out"]
    entry.accredited_hours = _parse_decimal(
        payload.get("accredited_hours", entry.accredited_hours),
        "accredited_hours",
    )
    entry.notes = payload.get("notes", "").strip()
    entry.full_clean()
    entry.save()
    return entry


def _summary_payload(entries):
    total_worked = Decimal("0.00")
    total_credited = Decimal("0.00")
    total_target = Decimal("0.00")
    weekly = {}

    for entry in entries:
        total_worked += entry.worked_hours
        total_credited += entry.credited_hours
        total_target += entry.target_hours
        year, week, _ = entry.work_date.isocalendar()
        key = f"{year}-W{week:02d}"
        if key not in weekly:
            weekly[key] = {
                "week": key,
                "days": 0,
                "worked_hours": Decimal("0.00"),
                "credited_hours": Decimal("0.00"),
                "target_hours": Decimal("0.00"),
            }
        weekly[key]["days"] += 1
        weekly[key]["worked_hours"] += entry.worked_hours
        weekly[key]["credited_hours"] += entry.credited_hours
        weekly[key]["target_hours"] += entry.target_hours

    weekly_rows = []
    for key, item in sorted(weekly.items(), reverse=True):
        weekly_rows.append(
            {
                "week": key,
                "days": item["days"],
                "worked_hours": float(item["worked_hours"].quantize(Decimal("0.01"))),
                "credited_hours": float(item["credited_hours"].quantize(Decimal("0.01"))),
                "target_hours": float(item["target_hours"].quantize(Decimal("0.01"))),
                "variance_hours": float(
                    (item["credited_hours"] - item["target_hours"]).quantize(Decimal("0.01"))
                ),
            }
        )

    return {
        "totals": {
            "days": len(entries),
            "worked_hours": float(total_worked.quantize(Decimal("0.01"))),
            "credited_hours": float(total_credited.quantize(Decimal("0.01"))),
            "target_hours": float(total_target.quantize(Decimal("0.01"))),
            "variance_hours": float((total_credited - total_target).quantize(Decimal("0.01"))),
        },
        "weekly": weekly_rows,
    }


@csrf_exempt
def entry_collection(request):
    if request.method == "GET":
        entries = list(DTRRecord.objects.all())
        return JsonResponse(
            {
                "entries": [entry.to_dict() for entry in entries],
                **_summary_payload(entries),
            }
        )

    if request.method == "POST":
        try:
            payload = _payload_from_request(request)
            entry = _build_entry(DTRRecord(), payload)
            return JsonResponse(entry.to_dict(), status=201)
        except ValueError as error:
            return HttpResponseBadRequest(str(error))
        except Exception as error:
            return HttpResponseBadRequest(str(error))

    return JsonResponse({"detail": "Method not allowed."}, status=405)


@csrf_exempt
def entry_detail(request, entry_id):
    entry = get_object_or_404(DTRRecord, id=entry_id)

    if request.method == "PUT":
        try:
            payload = _payload_from_request(request)
            entry = _build_entry(entry, payload)
            return JsonResponse(entry.to_dict())
        except ValueError as error:
            return HttpResponseBadRequest(str(error))
        except Exception as error:
            return HttpResponseBadRequest(str(error))

    if request.method == "DELETE":
        entry.delete()
        return JsonResponse({"deleted": True})

    return JsonResponse({"detail": "Method not allowed."}, status=405)


@csrf_exempt
def import_entries(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed."}, status=405)

    uploaded_file = request.FILES.get("file")
    if uploaded_file is None:
        return HttpResponseBadRequest("Attach a file to import.")

    fallback_accredited_hours = request.POST.get("default_accredited_hours", "2")

    try:
        rows = _load_uploaded_rows(uploaded_file)
    except ValueError as error:
        return HttpResponseBadRequest(str(error))

    imported = []
    errors = []

    for index, row in enumerate(rows, start=2):
        try:
            payload = _row_to_payload(row, fallback_accredited_hours)
            existing = DTRRecord.objects.filter(work_date=payload["work_date"]).first()
            entry = _build_entry(existing or DTRRecord(), payload)
            imported.append(entry.to_dict())
        except Exception as error:
            errors.append(f"Row {index}: {error}")

    entries = list(DTRRecord.objects.all())
    return JsonResponse(
        {
            "imported_count": len(imported),
            "error_count": len(errors),
            "errors": errors[:20],
            "entries": [entry.to_dict() for entry in entries],
            **_summary_payload(entries),
        }
    )


def summary_view(request):
    entries = list(DTRRecord.objects.all())
    return JsonResponse(_summary_payload(entries))
