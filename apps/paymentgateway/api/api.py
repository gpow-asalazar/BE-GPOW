import json
import environ
import requests
from . import paypal
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.response import Response
from greenpowbackend.settings.base import ENV
from rest_framework.permissions import IsAuthenticated
from permissions.PermissionGuard import HasPermission
from apps.whmcpanel.api import whmcs
from bs4 import BeautifulSoup
from django.db import connection
from apps.whmcpanel.models import Tblinvoices, Tblorders


env = environ.Env()
# reading .env file
environ.Env.read_env()

activeEnv = env('ACTIVE_ENV')  # Current active environment
whmcs_base_url = ENV[activeEnv]['BASE_URL']


def invoice_permission(view_func):
    def wrapped_view(self, request, *args, **kwargs):
        try:
            invoice = Tblinvoices.objects.get(id=kwargs['invoiceid'])
            user_id = invoice.userid

            permission_classes = [IsAuthenticated,
                                  HasPermission('invoices', user_id)]
            for permission in permission_classes:
                if not permission().has_permission(request, view_func):
                    return Response({'error': 'Permission Denied'}, status=status.HTTP_403_FORBIDDEN)

        except Tblinvoices.DoesNotExist:
            return Response({'error': 'Resource not found'}, status=status.HTTP_404_NOT_FOUND)

        return view_func(self, request, client_id=user_id, *args, **kwargs)

    return wrapped_view

# An Example to interact with paypal api


class PaypalTransactions(APIView):

    def get(self, request):

        paypal_product_detail = paypal.get_product_detail(
            'PROD-8TY9998355900633B')

        return Response(paypal_product_detail, status=status.HTTP_200_OK)


class PaypalPlanAPIView(APIView):

    @invoice_permission
    def post(self, request, invoiceid, client_id):

        # Initial state of the paypal plan response
        plan = {}

        data = whmcs.customRequest(params={
            'action': 'CreateSsoToken',
            'client_id': client_id
        })

        session = requests.Session()

        res = session.get(data['redirect_url'], allow_redirects=False)

        session.cookies = res.cookies

        response = session.get(
            url=f'{whmcs_base_url}viewinvoice.php?id={invoiceid}')

        # get html page
        html_content = response.content.decode('utf-8')

        soup = BeautifulSoup(html_content, 'html.parser')

        # find input element with csrf token
        token_input = soup.find('input', attrs={'name': 'token'})

        # get the value from the csrf input
        if token_input:
            # csrf_token value
            token_value = token_input.get('value')
            data = session.post(
                f'{whmcs_base_url}paypal/checkout/order/create?invoiceid={invoiceid}', json={"token": token_value})

            plan = data.json()

        else:
            return Response({'error': 'error setting up plan. Please try again'}, status=status.HTTP_400_BAD_REQUEST)

        return Response({**plan, 'cToken': token_value, 'session': session.cookies.get_dict()}, status=status.HTTP_200_OK)


class PaypalPaymentAPIView(APIView):

    @invoice_permission
    def post(self, request, invoiceid, client_id):

        try:

            # cookies: The authorized whmcs client cookies of the previous request (PaypalPlan)
            cookies = request.data.get('session')
            token = request.data.get('token')
            paypal_order_id = request.data.get('paypalorderid')
            paypal_subscription_id = request.data.get('paypalsubid')

            if not (token and paypal_order_id and paypal_subscription_id):
                return Response({"error": "missing required params"}, status=status.HTTP_400_BAD_REQUEST)

            response = requests.post(
                f'{whmcs_base_url}paypal/checkout/payment/verify?invoiceid={invoiceid}',
                json={
                    "token": token,
                    "invoiceid": f'{invoiceid}',
                    "paypalorderid": paypal_order_id,
                    "paypalsubid": paypal_subscription_id,
                },
                cookies=cookies
            )

            if response.status_code == status.HTTP_200_OK:
                return Response(response.json(), status=status.HTTP_200_OK)
            else:
                return Response({"error": "Error verifying the payment"}, status=response.status_code)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class InvoicePaymentMethodAPIView(APIView):

    # Update the payment method set on the invoice in whmcs
    def patch(self, request, invoiceid):
        try:
            invoice = Tblinvoices.objects.get(id=invoiceid)
        except Tblinvoices.DoesNotExist:
            return Response({"error": "resource not found"}, status=status.HTTP_404_NOT_FOUND)

        self.permission_classes = [
            IsAuthenticated, HasPermission('invoices', invoice.userid)]
        self.check_permissions(request)

        try:

            payment_method = request.data.get('paymentmethod')
            if not payment_method:
                return Response({"error": "Payment method not provided"}, status=status.HTTP_400_BAD_REQUEST)

            invoice.paymentmethod = payment_method
            invoice.updated_at = timezone.now()
            invoice.save(update_fields=['paymentmethod', 'updated_at'])

            return Response({"success": "Payment method updated successfully"}, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# Check if an invoice is related to an order.


class InvoiceOrderAPIView(APIView):

    def get(self, request, invoiceid):

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT 
                tblinvoices.id AS invoiceid, 
                tblinvoices.invoicenum, 
                tblinvoices.userid, 
                tblinvoices.date, 
                tblinvoices.duedate,
                tblinvoices.datepaid, 
                tblinvoices.last_capture_attempt AS lastcaptureattempt, 
                tblinvoices.subtotal, 
                tblinvoices.credit,
                tblinvoices.tax, 
                tblinvoices.tax2, 
                tblinvoices.total, 
                tblinvoices.taxrate, 
                tblinvoices.taxrate2, 
                tblinvoices.status, 
                tblinvoices.paymentmethod,
                tblinvoices.notes,
                COALESCE(order_data.orderid, '') AS orderid,
                tblcurrencies.prefix AS currencyprefix,
                tblcurrencies.suffix AS currencysuffix,
                JSON_OBJECT(
                    'item', item_data.items
                ) AS items
            FROM tblinvoices
            LEFT JOIN (
                SELECT 
                    invoiceid,
                    JSON_ARRAYAGG(
                        JSON_OBJECT(
                            'id', tblinvoiceitems.id,
                            'type', tblinvoiceitems.type,
                            'relid', tblinvoiceitems.relid,
                            'description', tblinvoiceitems.description,
                            'amount', tblinvoiceitems.amount,
                            'taxed', tblinvoiceitems.taxed
                        )
                    ) AS items
                FROM tblinvoiceitems
                GROUP BY invoiceid
            ) AS item_data ON tblinvoices.id = item_data.invoiceid
            LEFT JOIN (
                SELECT 
                    invoiceid,
                    id AS orderid
                FROM tblorders
            ) AS order_data ON tblinvoices.id = order_data.invoiceid
            LEFT JOIN tblclients ON tblinvoices.userid = tblclients.id
            LEFT JOIN tblcurrencies ON tblclients.currency = tblcurrencies.id
            WHERE tblinvoices.id = %s
            """, [invoiceid]
            )

            columns = [col[0] for col in cursor.description]
            result = cursor.fetchone()

            if result:
                invoice = dict(zip(columns, result))

                self.permission_classes = [
                    IsAuthenticated, HasPermission('invoices', invoice['userid'])]
                self.check_permissions(request)

                items_list = json.loads(invoice['items'])
                invoice['items'] = {
                    'item': items_list['item']
                }

                return Response(invoice, status=status.HTTP_200_OK)

            else:
                return Response({"error": "resource not found"}, status=status.HTTP_404_NOT_FOUND)
