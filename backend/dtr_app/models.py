from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


LUNCH_BREAK_HOURS = Decimal("1.0")
FULL_DAY_HOURS = Decimal("8.0")
DEFAULT_ACCREDITED_HOURS = Decimal("2.0")
DAILY_CREDIT_CAP_HOURS = Decimal("10.0")


class DTRRecord(models.Model):
    work_date = models.DateField(unique=True)
    time_in = models.TimeField()
    time_out = models.TimeField()
    accredited_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=DEFAULT_ACCREDITED_HOURS,
        validators=[MinValueValidator(Decimal("0.0"))],
    )
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-work_date"]

    def __str__(self):
        return f"{self.work_date}"

    @property
    def worked_hours(self):
        start_minutes = self.time_in.hour * 60 + self.time_in.minute
        end_minutes = self.time_out.hour * 60 + self.time_out.minute
        total_minutes = max(end_minutes - start_minutes, 0)
        raw_hours = Decimal(total_minutes) / Decimal("60")
        if raw_hours >= Decimal("5"):
            raw_hours -= LUNCH_BREAK_HOURS
        return raw_hours.quantize(Decimal("0.01"))

    @property
    def credited_hours(self):
        return min(
            self.worked_hours + self.accredited_hours,
            DAILY_CREDIT_CAP_HOURS,
        ).quantize(Decimal("0.01"))

    @property
    def target_hours(self):
        return DAILY_CREDIT_CAP_HOURS.quantize(Decimal("0.01"))

    @property
    def variance_hours(self):
        return (self.credited_hours - self.target_hours).quantize(Decimal("0.01"))

    def to_dict(self):
        iso_year, iso_week, _ = self.work_date.isocalendar()
        return {
            "id": self.id,
            "work_date": self.work_date.isoformat(),
            "time_in": self.time_in.strftime("%H:%M"),
            "time_out": self.time_out.strftime("%H:%M"),
            "accredited_hours": float(self.accredited_hours),
            "worked_hours": float(self.worked_hours),
            "credited_hours": float(self.credited_hours),
            "target_hours": float(self.target_hours),
            "variance_hours": float(self.variance_hours),
            "notes": self.notes,
            "iso_year": iso_year,
            "iso_week": iso_week,
        }
