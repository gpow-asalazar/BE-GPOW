import secrets
from django.db import models
from django.conf import settings
from datetime import datetime
from apps.whmcpanel.models import Tblservers

# Create your models here.


class CarbonCalculations(models.Model):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255)
    calculation_date = models.DateField()
    total_tons = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "carbon_calculations"
        verbose_name_plural = "Carbon Calculations"

    def __str__(self):
        formatted_date = self.calculation_date.strftime("%b %d, %Y")
        return f"Carbon calculation - {formatted_date}"


class CarbonCompensations(models.Model):
    TYPE_CHOICES = [
        ("climatetrade", "Climatetrade"),
        ("custom", "Custom"),
    ]

    id = models.AutoField(primary_key=True)
    calculation = models.ForeignKey(CarbonCalculations, on_delete=models.CASCADE)
    project_id = models.IntegerField()
    order_id = models.IntegerField(null=True, blank=True)
    tons = models.DecimalField(max_digits=10, decimal_places=2)
    certificate_url = models.URLField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    compensation_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)
    notes = models.CharField(max_length=255, null=True, blank=True)
    country_code = models.CharField(max_length=4, null=True, blank=True)
    project_image = models.URLField(null=True, blank=True)
    project_name = models.CharField(max_length=255, null=True, blank=True)
    type = models.CharField(
        max_length=12, choices=TYPE_CHOICES, null=True, blank=True, default=None
    )

    class Meta:
        db_table = "carbon_compensations"
        verbose_name_plural = "Carbon Compensations"

    def __str__(self):
        formatted_date = self.calculation.calculation_date.strftime("%b %d, %Y")
        return f"carbon compensation for calculation on {formatted_date}"


class CarbonZones(models.Model):
    id = models.AutoField(primary_key=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    country_code = models.CharField(max_length=4, null=True, blank=True)
    region = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "carbon_zones"
        verbose_name_plural = "carbon zones"
        ordering = ["country"]

    def __str__(self):
        return f"{self.region} - {self.country}"


class CarbonServerZones(models.Model):
    id = models.AutoField(primary_key=True)
    server = models.ForeignKey(Tblservers, on_delete=models.CASCADE)
    zone = models.ForeignKey(CarbonZones, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "server_zones"
        verbose_name_plural = "Server Zones"
        ordering = ["server__id"]

    def __str__(self):
        return f"ID: {self.server.id} - {self.server.name} - {self.zone.region}"


"""
Carbon compensation - GreenSites WordPress Plugin
"""


class CarbonAuthToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token = models.CharField(max_length=64, unique=True)
    client_id = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = secrets.token_hex(32)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Token for {self.user.username}"


class AuthorizedDomain(models.Model):
    token = models.ForeignKey(
        CarbonAuthToken,
        on_delete=models.SET_NULL,
        related_name="authorized_domains",
        null=True,
    )
    domain = models.CharField(max_length=255)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("token", "domain")


class CarbonReport(models.Model):
    authorized_domain = models.ForeignKey(
        AuthorizedDomain, on_delete=models.CASCADE, related_name="reports"
    )
    month = models.DateField()
    visits = models.IntegerField()
    carbon_grams = models.FloatField()
    compensation_usd = models.DecimalField(max_digits=10, decimal_places=2, blank=True)
    certificate_url = models.URLField(null=True, blank=True)
    invoiceid = models.IntegerField(null=True, blank=True)
    reported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = (
            "authorized_domain",
            "month",
        )  # evita duplicados por mes/dominio
        ordering = ["-month"]

    def __str__(self):
        return f"{self.authorized_domain.domain} - {self.month.strftime('%Y-%m')} - {self.compensation_usd}$"
