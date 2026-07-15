from django.urls import path
from apps.opennebula.api.api import (
    VMDetailsAPIVIEW,
    VMsshKeyAPIVIEW,
    VMmonitoringAPIVIEW,
    VMLastMonitoringRecordAPIVIEW,
    VMhostnameAPIVIEW,
    VMPasswordAPIVIEW,
    VMControlStateAPIVIEW,
)

urlpatterns = [
    path("api/one-vm-info/<str:vm_id>", VMDetailsAPIVIEW.as_view(), name="one-vm-info"),
    path(
        "api/one-vm-ssh-key/<str:vm_id>",
        VMsshKeyAPIVIEW.as_view(),
        name="o-vm-add-ssh-key",
    ),
    path(
        "api/one-vm-last-monitoring/<str:vm_id>",
        VMLastMonitoringRecordAPIVIEW.as_view(),
        name="one-vm-last-monitoring",
    ),
    path(
        "api/one-vm-monitoring/<str:vm_id>",
        VMmonitoringAPIVIEW.as_view(),
        name="one-vm-monitoring",
    ),
    path(
        "api/one-update-vm-hosting",
        VMhostnameAPIVIEW.as_view(),
        name="one-update-vm-hosting",
    ),
    path(
        "api/one-update-vm-password",
        VMPasswordAPIVIEW.as_view(),
        name="one-update-vm-password",
    ),
    path(
        "api/one-vm-control-state/<str:vm_id>",
        VMControlStateAPIVIEW.as_view(),
        name="one-vm-control-state",
    ),
]
