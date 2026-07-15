from django.db import models
from apps.whmcpanel.models import Tblservers

# Create your models here.


class OneVmZone(models.Model):
    id = models.AutoField(primary_key=True)
    server = models.ForeignKey(Tblservers, on_delete=models.CASCADE)
    vm_id = models.IntegerField()
    dynamo_id = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "onevm_zone"
        verbose_name_plural = "Onevm zone"

    def __str__(self):
        return f"Server ID: {self.server.id} - {self.server.name} - VM_ID: {self.vm_id}"
