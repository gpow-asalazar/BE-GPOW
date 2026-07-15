import uuid
import datetime
from django.db import models

# Create your models here.


class Tblsslorders(models.Model):
    userid = models.IntegerField()
    serviceid = models.IntegerField()
    addon_id = models.IntegerField()
    remoteid = models.TextField()
    module = models.TextField()
    certtype = models.TextField()
    configdata = models.TextField()
    authdata = models.TextField(blank=True, null=True)
    completiondate = models.DateTimeField()
    status = models.TextField()
    certificate_expiry_date = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblsslorders'


class AutoSubdomains(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subdomain_name = models.CharField(max_length=100)
    zone_id = models.UUIDField(editable=False, blank=True, null=True)
    record_id = models.UUIDField(editable=False, blank=True, null=True)
    created_at = models.DateTimeField(default=datetime.datetime.now)

    class Meta:
        managed = False


class ServiceSubdomains(models.Model):
    autosubdomainid = models.ForeignKey(
        AutoSubdomains, on_delete=models.CASCADE)
    serviceid = models.IntegerField()
    nameservers = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(default=datetime.datetime.now)

    class Meta:
        managed = False
