from django.contrib import admin
from .models import OneVmZone

# Register your models here.


class OnVmZoneAdmin(admin.ModelAdmin):
    def log_addition(self, request, object, message):
        pass

    def log_change(self, request, object, message):
        pass


admin.site.register(OneVmZone, OnVmZoneAdmin)
