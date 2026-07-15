from django.urls import path
from apps.paymentgateway.api.api import (
    PaypalPlanAPIView,
    PaypalPaymentAPIView,
    InvoicePaymentMethodAPIView,
    InvoiceOrderAPIView
)

urlpatterns = [
    path('api/paypal-plan/<int:invoiceid>', PaypalPlanAPIView.as_view()),
    path('api/paypal-verify-payment/<int:invoiceid>',
         PaypalPaymentAPIView.as_view()),
    path('api/invoice-payment-method/<int:invoiceid>',
         InvoicePaymentMethodAPIView.as_view()),
    path('api/invoice-details/<int:invoiceid>', InvoiceOrderAPIView.as_view())
]
