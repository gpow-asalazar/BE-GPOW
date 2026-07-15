from django.urls import path
from . import views

urlpatterns = [
    path('', views.admin_home, name='backoffice_admin'),
    path('m2/', views.m2_dashboard, name='m2_dashboard'),
    path('m2/get-client-services', views.m2_unpaid_invoices, name='m2_unpaid_invoices'),
    path('m2/update-invoices', views.update_invoices, name="update-invoices"),
    path('m2/clients-several-invoices', views.m2clients_severalInvoices, name="m2-client-several-invoices")
]
