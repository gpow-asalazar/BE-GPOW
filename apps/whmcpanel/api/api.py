import re
import json
import array
import environ
import requests
import stripe
import base64
import datetime
import itertools
import xmltodict
from . import whmcs
import pandas as pd
from django.db import connection
import xml.etree.ElementTree as ET
from django.core import serializers
from django.forms import model_to_dict
from rest_framework import generics, status
from greenpowbackend.settings.base import ENV
from django.db.models import Subquery, OuterRef, Sum, Count
from urllib.parse import urlencode, parse_qs
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from apps.whmcssupport.models import Tbltickets
from apps.whmcpanel.models import Tblhosting, Tblproducts, Tblservers, Tblcreditcards, Tblcancelrequests, Tblpricing, Tbldomainpricing, Tblpaymethods, Tbldomains, Tblinvoices, Tblorders
from apps.whmcpanel.api.serializers import ClientHostingSerializer, CreditCardSerializer
from django_cognito_jwt import JSONWebTokenAuthentication
from drf_spectacular.utils import extend_schema
from permissions.PermissionGuard import HasPermission
import secrets
import string
from MySQLdb.cursors import DictCursor
from .documentation import Descriptions
from apps.whmcpanel.api.cpanel_functions import cpanel_user_session_request


env = environ.Env()
# reading .env file
environ.Env.read_env()

activeEnv = env('ACTIVE_ENV')  # Current active environment
whmcs_base_url = ENV[activeEnv]['BASE_URL']

enom_user = env('ENOM_USER')
enom_apikey = env('ENOM_API_KEY')
enom_url = env('ENOM_BASE_URL')
stripe_api_key = env('STRIPE_SECRET_KEY')

# Namecheap
NAMECHEAP_ENDPOINT = env('NAMECHEAP_ENDPOINT')
NAMECHEAP_API_USER = env('NAMECHEAP_API_USER')
NAMECHEAP_API_KEY = env('NAMECHEAP_API_KEY')
NAMECHEAP_CLIENT_IP = env('NAMECHEAP_CLIENT_IP')

# Products
SINGLE_HOSTING_GID = env('SINGLE_HOSTING_GID')
BUNDLE_HOSTING_GID = env('BUNDLE_HOSTING_GID')
VPS_GID = env('VPS_GID')

namecheap_credentials = {
    'ApiUser': NAMECHEAP_API_USER,
    'ApiKey': NAMECHEAP_API_KEY,
    'UserName': NAMECHEAP_API_USER,
    'ClientIp': NAMECHEAP_CLIENT_IP,
}

enom_credentials = {
    'uid': enom_user,
    'pw': enom_apikey,
    'responsetype': 'xml'
}


headers = {"Content-Type": "application/x-www-form-urlencoded"}


stripe.api_key = stripe_api_key


def getHostingProductFields(hosting):
    product = Tblproducts.objects.get(id=hosting.packageid)
    hosting.product_name = product.name
    hosting.product_description = product.description
    hosting.product_type = product.type
    hosting.product_servertype = product.servertype
    hosting.product_gid = product.gid


class ClientProductsAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission('products')]

    def get(self, request, client_id=None):

        if (client_id):
            products = []
            clientHostings = Tblhosting.objects.filter(
                userid=client_id, domainstatus='Active')

            for hosting in clientHostings:
                getHostingProductFields(hosting)
                if (hosting.product_type == 'hostingaccount'):
                    products.append(hosting)

            clientHostings_serializer = ClientHostingSerializer(
                products, many=True)

            return Response(clientHostings_serializer.data, status=status.HTTP_200_OK)

        return Response({"message": 'client_id parameter was not provided'}, status=status.HTTP_400_BAD_REQUEST)


class SingleSignOncPanelAPIView(APIView):
    # https://69.175.61.114:2087/json-api/create_user_session?api.version=1&user=isadev&service=cpaneld
    authentication_classes = (JSONWebTokenAuthentication,)

    @extend_schema(
        tags=['Cpanel'],
    )
    def get(self, request, service_id=None):

        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            server = Tblservers.objects.get(id=hosting.server)
            app = request.query_params.get('app')

            # hosting.userid is the client_id of the client that owns the hosting
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/create_user_session'
            params = {'api.version': '1',
                      'user': hosting.username, 'service': 'cpaneld'}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            # Add app to request if exist to create a quick shortcut
            if (app is not None):
                params['app'] = app

            response = requests.get(url, params=params, headers=headers)

            singleSignOnData = response.json()

            return Response(data=singleSignOnData['data'], status=status.HTTP_200_OK)

    get.__doc__ = Descriptions.cpanel_service_session


class HostingDetailAPIview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    @extend_schema(
        tags=['Cpanel']
    )
    def get(self, request, service_id=None):

        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            server = Tblservers.objects.get(id=hosting.server)

            # hosting.userid is the client_id of the client that owns the hosting
            self.permission_classes = [
                IsAuthenticated, HasPermission('products', hosting.userid)]
            self.check_permissions(request)

           # create nameservers dictionary
            nameservers = {
                'nameserver1': server.nameserver1,
                'nameserver2': server.nameserver2,
                'nameserver3': server.nameserver3,
                'nameserver4': server.nameserver4,
                'nameserver5': server.nameserver5
            }

            getHostingProductFields(hosting)
            hosting_serializer = ClientHostingSerializer(hosting)

            # Search services in tblcancelrequests tables by service id to check if request exists for that service
            try:
                cancel_data = Tblcancelrequests.objects.get(
                    relid=service_id)

                cancel_request = model_to_dict(cancel_data)

            except Tblcancelrequests.DoesNotExist:
                # Handle the case when the record is not found
                cancel_request = None
            except Exception as e:
                # Handle other exceptions
                cancel_request = None

            # https://69.175.61.114:2087/json-api/uapi_cpanel?api.version=1&cpanel.function=get_stats&cpanel.module=StatsBar&cpanel.user=isadev&display=sharedip|fileusage

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '1', 'cpanel.function': 'get_usages',
                      'cpanel.module': 'ResourceUsage', 'cpanel.user': hosting.username, }
            server_statistics_params = {'api.version': '1', 'cpanel.function': 'get_stats',
                                        'cpanel.module': 'StatsBar', 'cpanel.user': hosting.username, 'display': 'sharedip'}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}
            usage_response = requests.get(url, params=params, headers=headers)
            statistics_response = requests.get(
                url, params=server_statistics_params, headers=headers)

            server_statistics = []
            server_usage = []

            stats = statistics_response.json()
            usage = usage_response.json()

            if 'data' in stats:
                server_statistics = stats['data']['uapi']['data']

            if 'data' in usage:
                server_usage = usage['data']['uapi']['data']

            return Response({**hosting_serializer.data,
                             'server_usage': server_usage,
                             'statistics': server_statistics,
                             'nameservers': nameservers,
                             'cancel_request': cancel_request
                             },
                            status=status.HTTP_200_OK
                            )

        return Response({"message": 'service_id parameter was not provided!'}, status=status.HTTP_400_BAD_REQUEST)


class HostingEmailAccountAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    @extend_schema(
        tags=['Cpanel']
    )
    def post(self, request):
        if (request.data['serviceId'] and request.data['email'] and request.data['password']):
            email = request.data['email']
            password = request.data['password']
            serviceId = request.data['serviceId']

            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            # hosting.userid is the client_id of the client that owns the hosting
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '1', 'cpanel.function': 'add_pop', 'cpanel.module': 'Email',
                      'cpanel.user': hosting.username, 'email': f'{email}@{hosting.domain}', 'password': password}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            response = requests.post(url, params=params, headers=headers)
            email_account = response.json()

            return Response(email_account, status=status.HTTP_200_OK)

        return Response({"message": 'The following parameters are required: serviceId, email, password'}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, service_id=None):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            app = request.query_params.get('app')
            endpoint = 'execute/Email/list_pops'

            data = cpanel_user_session_request(hosting, app, endpoint)
            response = data.json()
            return Response(response, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        if (request.data['serviceId']):
            hosting = Tblhosting.objects.get(id=request.data['serviceId'])
            email = request.data['email']

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            params = {'email': email}
            app = request.query_params.get('app')
            endpoint = 'execute/Email/delete_pop'

            data = cpanel_user_session_request(
                hosting, app, endpoint, params, 'delete')
            response = data.json()
            return Response(response, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class DomainSearchAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, domain=None):
        if (domain):
            original_domain = domain
            # Split the domain by '.' to get the sld and tld separated
            domain_parts = domain.split('.', 1)

            domainSearched = {
                'domain': original_domain,
                'price': '0'
            }

            # If domain comes with not TLD, add com as default
            if (len(domain_parts) == 1):
                domain_parts.append('com')
                domainSearched['domain'] = domainSearched['domain']+'.com'

            # Base ENOM credentials to authenticate into the api
            credentials = {
                'uid': enom_user,
                'pw': enom_apikey,
                'responsetype': 'xml'
            }

            # Build the spotlight domain options to search for
            spotlight_tld = ['.com', '.net', '.org', '.info']
            domain_list = []
            for tld in spotlight_tld:
                domain_list.append(domain_parts[0] + tld)

            search_params = {
                'command': 'check',
                'sld': domain_parts[0],
                'tld': domain_parts[1],
            }

            spotlight_params = {
                **search_params,
                'DomainList': ",".join(domain_list),
                **credentials
            }

            name_spinner_params = {
                'command': 'nameSpinner',
                'sld': domain_parts[0],
                'tld': domain_parts[1],
                'MaxResults': '10',
                **credentials
            }

            # search the availability of the main domain
            search_response = requests.get(
                enom_url, params={**search_params, **credentials})
            search_result = xmltodict.parse(search_response.content)[
                'interface-response']

            if 'errors' in search_result .keys():
                return Response({'message': search_result['errors']['Err1']}, status=status.HTTP_400_BAD_REQUEST)

            if (search_result['RRPCode'] == '210'):
                isAvailable = True
            else:
                isAvailable = False

            # search the availability of the spotlight domains
            response = requests.get(enom_url, params=spotlight_params)
            search_dict = xmltodict.parse(response.content)[
                'interface-response']

            # get TLD yearly register pricing
            tld_register_pricing = whmcs.getTLDYearlyRegisterPricing()

            def getTldPricing(tld):
                if (tld in tld_register_pricing.keys()):
                    return tld_register_pricing[tld]
                else:
                    return ''

            if isAvailable:
                domainSearched['price'] = getTldPricing(domain_parts[1])

            spotlight_domains = []
            for i in range(1, int(search_dict['DomainCount'])+1):
                rrp_code = search_dict[f"RRPCode{i}"]
                if rrp_code == "210":
                    domain = search_dict[f"Domain{i}"]
                    if (domain != domainSearched['domain']):
                        tld = domain.split('.', 1)[1]
                        price = getTldPricing(tld)

                        spot_dict = {'domain': domain, 'price': price}
                        spotlight_domains.append(spot_dict)

            # get domain nameSpinner
            spinner_response = requests.get(
                enom_url, params=name_spinner_params)
            name_spinner = xmltodict.parse(spinner_response.content)[
                'interface-response']

            domain_suggested = []
            if not 'errors' in name_spinner.keys():
                # Get suggestion doamins with prices

                tld_suggestions = ['com', 'net']
                suggested_domains = name_spinner['namespin']['domains']['domain']

                # If only return onw suggestion, the query returns a single dict.
                if (type(suggested_domains) is not list):
                    suggested_domains = [suggested_domains]

                for domain in suggested_domains:

                    for tld in tld_suggestions:
                        key = '@'+tld
                        if (domain[key] == 'y'):
                            domainName = domain['@name']+'.'+tld
                            # Chekc if the domain is not already in spotlight domains to avoid duplicates
                            domainLower = domainName.lower()
                            if domainLower not in [domain["domain"] for domain in spotlight_domains] and domainLower != domainSearched['domain']:
                                sdomain = {'domain': domainLower,
                                           'price': getTldPricing(tld)}
                                domain_suggested.append(sdomain)

            return Response({
                'available': isAvailable,
                'domain_searched': domainSearched,
                'spotlight_domains': spotlight_domains,
                'name_spinner': domain_suggested,
            }, status=status.HTTP_200_OK)
        else:
            return Response({"message": 'Please provide a valid domain'}, status=status.HTTP_400_BAD_REQUEST)

# Find the matching paymethod from stripe into whmcs with the pstripe payment method id


def find_paymethod(paymethods, method):
    for paymethod in paymethods:
        remote_token = paymethod.get('remote_token', '')
        if remote_token:
            token_data = json.loads(remote_token)
            if token_data.get('method') == method:
                return paymethod
    return None


class ClientPaymentMethodAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # List payment methods of stripe customer
    def get(self, request, customerId):

        if (customerId):
            method_list = []
            paymentMethods = stripe.Customer.list_payment_methods(
                customerId,
                type="card",
            )

            clientId = request.query_params.get('clientId')
            if (clientId):
                try:
                    defaultPaymentMethod = Tblpaymethods.objects.get(
                        contact_id=clientId, order_preference=0, deleted_at__isnull=True)

                    paymethodData = whmcs.getPaymethodById(
                        clientId, defaultPaymentMethod.id)

                    if paymethodData['result'] == 'success':
                        token_data = json.loads(
                            paymethodData['paymethods'][0]['remote_token'])

                        defaultMethod = token_data['method']

                except Tblpaymethods.DoesNotExist:
                    defaultMethod = ''

            if (len(paymentMethods['data']) > 0):
                for method in paymentMethods['data']:
                    customerMethod = {
                        "id": method["id"],
                        "billing_details": method["billing_details"],
                        "brand": method["card"]["brand"],
                        "exp_month": method["card"]["exp_month"],
                        "exp_year": str(method["card"]["exp_year"]),
                        "last4": method["card"]["last4"],
                    }

                    if (clientId and customerMethod['id'] == defaultMethod):
                        customerMethod['default'] = True

                    method_list.append(customerMethod)

            return Response(method_list, status=status.HTTP_200_OK)
        else:
            return Response({"message": 'The following parameters are required: customerId'}, status=status.HTTP_400_BAD_REQUEST)

    # Attach the payment method and update it if required in stripe
    def post(self, request):
        if (request.data['paymentId'] and request.data['customerId'] and request.data['clientId']):
            try:
                # Attach a payment method to a client in stripe
                data = stripe.PaymentMethod.attach(
                    request.data['paymentId'],
                    customer=request.data['customerId']
                )
                # add the payment method in WHMCS database for automatic charges

                url = f'{whmcs_base_url}addcard.php'
                cardType = data['card']['brand'].capitalize()
                params = {
                    "customer": request.data['customerId'],
                    "paymentMethod": request.data['paymentId'],
                    "clientid": request.data['clientId'],
                    "lastFour": data['card']['last4'],
                    "type": cardType,
                    "expiryDate": f"{data['card']['exp_month']}/{data['card']['exp_year']}",
                }

                try:
                    response = requests.post(url, json=params)
                    response.raise_for_status()  # Raise an exception for 4xx/5xx status codes

                except requests.exceptions.RequestException as e:
                    print('An error occurred:', str(e))

                if 'details' in request.data:
                    # Update the  billing details of payment method in stripe if provided
                    updated = stripe.PaymentMethod.modify(
                        request.data['paymentId'], billing_details=request.data['details'])

                return Response(data, status=status.HTTP_200_OK)
            except stripe.error.StripeError as e:
                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"message": 'The following parameters are required: serviceId, email, password'}, status=status.HTTP_400_BAD_REQUEST)

    # Update a customer payment method in stripe
    def put(self, request):
        if (request.data['paymentMethodId'] and request.data['clientId'] and request.data['exp_month'] and request.data['exp_year']):

            try:
                clientId = request.data['clientId']
                paymentMethodId = request.data['paymentMethodId']
                cardExpiry = f"{str(request.data['exp_month']).zfill(2)}{str(request.data['exp_year'])[-2:]}"

                payMethodsData = whmcs.getClientPayMethod(clientId)
                if (payMethodsData['result'] == 'success'):
                    paymethod = find_paymethod(
                        payMethodsData['paymethods'], paymentMethodId)

                    if (paymethod):
                        cardUpdated = whmcs.updatePayMethod(
                            clientId, paymethod['id'], cardExpiry)

                    if (cardUpdated['result'] == 'error'):
                        return Response(cardUpdated, status=status.HTTP_400_BAD_REQUEST)

            except requests.exceptions.RequestException as e:
                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(cardUpdated, status=status.HTTP_200_OK)

        return Response({"message": 'The following parameters are required: clientId, PaymentMethodId, exp_year, exp_month'}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        if not request.data.get('paymentMethodId') or not request.data.get('clientId'):
            return Response(
                {"message": "clientId y paymentMethodId son requeridos"},
                status=status.HTTP_400_BAD_REQUEST
            )

        client_id = request.data['clientId']
        payment_method_id = request.data['paymentMethodId']

        whmcs_result = None
        stripe_result = None

        try:
            # 1. Intentar borrar en WHMCS (no bloqueante)
            pay_methods = whmcs.getClientPayMethod(client_id)
            if pay_methods.get('result') == 'success':
                paymethod = find_paymethod(
                    pay_methods.get('paymethods', []),
                    payment_method_id
                )
                if paymethod:
                    whmcs_result = whmcs.deletePayMethod(client_id, paymethod['id'])

            # 2. Borrar SIEMPRE en Stripe
            stripe_result = stripe.PaymentMethod.detach(payment_method_id)

            # 3. Respuesta clara
            return Response(
                {
                    "stripe": "deleted",
                    "whmcs": whmcs_result if whmcs_result else "not found or not deleted"
                },
                status=status.HTTP_200_OK
            )

        except stripe.error.StripeError as e:
            return Response(
                {"stripe_error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        except requests.exceptions.RequestException as e:
            return Response(
                {"whmcs_error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )                                  


class SetDefaultPaymentMethodAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if (request.data['paymentMethodId'] and request.data['clientId']):

            try:
                clientId = request.data['clientId']
                paymentMethodId = request.data['paymentMethodId']

                payMethodsData = whmcs.getClientPayMethod(clientId)
                if (payMethodsData['result'] == 'success'):
                    paymethod = find_paymethod(
                        payMethodsData['paymethods'], paymentMethodId)

                    defaultPaymentMethod = Tblpaymethods.objects.get(
                        contact_id=clientId, order_preference=0, deleted_at__isnull=True)

                    if (paymethod):
                        newDefaultMethod = Tblpaymethods.objects.get(
                            id=paymethod['id'])

                        if (defaultPaymentMethod and newDefaultMethod):
                            defaultPaymentMethod.order_preference = newDefaultMethod.order_preference
                            newDefaultMethod.order_preference = 0

                            defaultPaymentMethod.save()
                            newDefaultMethod.save()
                        else:
                            return Response({'error': 'an error occurred trying to change default payment method. Please try again'}, status=status.HTTP_400_BAD_REQUEST)

            except requests.exceptions.RequestException as e:
                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            return Response({'message': 'default payment method updated'}, status=status.HTTP_200_OK)

        return Response({"message": 'The following parameters are required: clientId, PaymentMethodId, '}, status=status.HTTP_400_BAD_REQUEST)


class StripeSetupIntentAPIview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Create a setup intent in stripe and send the client_secret to the client
    def post(self, request):
        try:
            if (request.data['customerId']):
                intent = stripe.SetupIntent.create(
                    customer=request.data['customerId'], payment_method_types=["card"])

                data = {'client_secret': intent['client_secret']}

                return Response(data, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required: customerId'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class StripeCustomerAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Create a new customer in stripe
    def post(self, request):
        try:
            if (request.data['fullName'] and request.data['email'] and request.data['clientId']):
                name = request.data['fullName']
                email = request.data['email']

                newCustomer = {
                    'name': name,
                    'email': email,
                    'description': f'Customer for {name} ({email})',
                    'metadata': {
                        'clientId': request.data['clientId'],
                        'fullName': name,
                        'email': email
                    }
                }
                customer = stripe.Customer.create(**newCustomer)

                return Response(customer, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required:  fullName, email, clientId'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
    def get(self, request, customer_id):
        try:
            customer = stripe.Customer.retrieve(customer_id)

            if getattr(customer, "deleted", False):
                return Response(
                    {"error": "Customer deleted"},
                    status=status.HTTP_404_NOT_FOUND
                )

            return Response(customer, status=status.HTTP_200_OK)

        except stripe.error.InvalidRequestError:
            return Response(
                {"error": "Customer not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        except stripe.error.StripeError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class StripeChargeCustomerAPIview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Charge to a customer existing payment method
    def post(self, request):
        try:

            if (request.data['customer'] and request.data['paymentMethod'] and request.data['invoiceId'] and request.data['amount'] and request.data['clientId']):
                # convert the amount to pay in cents since stripe requires it
                
                intent_params = {
                    'invoiceid': request.data['invoiceId'],
                    'confirm': True,
                    'customer': request.data['customer'],
                    'paymentMethod': request.data['paymentMethod'],
                    'futureUsage': True
                }

                intent = whmcs.prepareStripePaymentIntent(**intent_params)
                transactionAmount = intent['amount'] / 100

                paymentIntent = stripe.PaymentIntent.create(
                    **intent, 
                    automatic_payment_methods={
                        "enabled": True,
                        "allow_redirects": "never"
                    }
                )

                if (paymentIntent):
                    # Get the charges applied to the card with the payment intent id
                    charges = stripe.Charge.list(
                        payment_intent=paymentIntent['id'])
                    # get the transaction Id form the charge

                    is_test_mode = stripe.api_key.startswith("sk_test")

                    transactionId = charges['data'][0]['balance_transaction']
                    amount_captured = charges['data'][0]['amount_captured'] / 100

                    #####
                    final_transaction_id = transactionId
                    payment_issues_date = datetime.datetime.fromtimestamp(
                        paymentIntent['created']).strftime('%Y-%m-%d %H:%M:%S')
                    
                    if transactionId and not is_test_mode:
                             # get transaction data
                        stripe_transaction = stripe.BalanceTransaction.retrieve(
                            transactionId)

                        # get transaction fee in USD
                        transaction_fee = whmcs.stripe_fee_usd(stripe_transaction)

                        invoicePayment = whmcs.addInvoicePayment(
                            request.data['invoiceId'], final_transaction_id, 'stripe', payment_issues_date, amount_captured, transaction_fee)
                    else:
                        final_transaction_id = f"test_tx_{paymentIntent['id']}"
                        transaction_fee = 0

                        invoicePayment = whmcs.addInvoicePayment(
                            request.data['invoiceId'], final_transaction_id, 'stripe', payment_issues_date, amount_captured, transaction_fee)

                    if (invoicePayment['result'] == 'success'):
                        result = {"invoice_paid": True}
                    else:
                        result = {"invoice_paid": False}

                return Response(paymentIntent, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required:  paymentMethod, invoiceId, customer, clientId'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.CardError as e:
            print(e.http_status)
            return Response({"error": e.user_message, "code": e.code}, status=status.HTTP_402_PAYMENT_REQUIRED)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class StripePaymentIntentAPIview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Create a payment intent for new cards
    def post(self, request):
        try:

            if (request.data['invoiceId']):

                intent_params = {
                    'invoiceid': request.data['invoiceId'],
                    'futureUsage': True,
                }

                customer = request.data.get('customer')
                if customer is not None:
                    intent_params['customer'] = customer

                intent = whmcs.prepareStripePaymentIntent(**intent_params)

                if (intent):
                    paymentIntent = stripe.PaymentIntent.create(
                        **intent,
                        automatic_payment_methods={
                            "enabled": True,
                            "allow_redirects": "never"
                        }
                    )

                    response = {
                        "paymentIntentId": paymentIntent['id'],
                        "client_secret": paymentIntent['client_secret']
                    }

                return Response(response, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required:  invoiceId'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class WhmcsAddInvoicePaymentAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Associate a payment with an invoice and link the transaction with the invoice where the client is paying with a new card
    def post(self, request):
        try:
            if (request.data['paymentIntentId'] and request.data['amount'] and request.data['clientId'] and request.data['invoiceId'] and request.data['paymentIntentCreatedOn']):
                amount = request.data['amount'] / 100
                paymentIntentId = request.data['paymentIntentId']
                paymentIntentCreated = request.data['paymentIntentCreatedOn']
                clientId = request.data['clientId']
                invoiceId = request.data['invoiceId']
                
                # Check if test mode for mockup response 
                is_test_mode = stripe.api_key.startswith("sk_test")

                if (paymentIntentId):
                    # Get the charges applied to the card with the payment intent id
                    charges = stripe.Charge.list(
                        payment_intent=paymentIntentId)
                    
                    # get the transaction Id form the charge
                    transactionId = charges['data'][0]['balance_transaction']
                    amount_captured = charges['data'][0]['amount_captured'] / 100
                    payment_issues_date = datetime.datetime.fromtimestamp(
                        paymentIntentCreated).strftime('%Y-%m-%d %H:%M:%S')
                    
                    final_transaction_id = transactionId

                    if transactionId and not is_test_mode:
                             # get transaction data
                        stripe_transaction = stripe.BalanceTransaction.retrieve(
                            transactionId)

                        # get transaction fee in USD
                        transaction_fee = whmcs.stripe_fee_usd(stripe_transaction)

                        invoicePayment = whmcs.addInvoicePayment(
                            invoiceId, final_transaction_id, 'stripe', payment_issues_date, amount_captured, transaction_fee)
                    else:
                        final_transaction_id = f"test_tx_{paymentIntentId}"
                        transaction_fee = 0

                        invoicePayment = whmcs.addInvoicePayment(
                            invoiceId, final_transaction_id, 'stripe', payment_issues_date, amount_captured, transaction_fee)
                   

                    if (invoicePayment['result'] == 'success'):
                        result = {"invoice_paid": True}
                    else:
                        result = {"invoice_paid": False}

                return Response(result, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required:  paymentIntentId, customer, clientId, paymentIntentCreatedOn'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class WhmcsAcceptOrderAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]
    # Accept order (only when the payment was successfully processed)

    def post(self, request):
        try:

            if (request.data['orderId']):
                orderId = request.data['orderId']
                response = whmcs.acceptOrder(orderId)

                return Response(response, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required: orderId'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class EnomNameServerAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Register custom nameservers in Enom
    def post(self, request):
        try:
            if (request.data['nameserver'] and request.data['ip']):
                ip = request.data['ip']
                nameserver = request.data['nameserver']

                params = {
                    'command': 'registernameserver',
                    'add': True,
                    'ip': ip,
                    'nsname': nameserver,
                }
                try:
                    response = requests.post(
                        enom_url, params={**params, **enom_credentials})
                    response_dict = xmltodict.parse(response.content)[
                        'interface-response']
                except requests.exceptions.RequestException as e:
                    return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

                return Response(response_dict, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required: nameserver, ip'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    # Update custom nameserver in Enom
    def put(self, request):
        try:
            if (request.data['nameserver'] and request.data['old_ip'] and request.data['new_ip']):
                oldip = request.data['old_ip']
                newip = request.data['new_ip']
                nameserver = request.data['nameserver']

                params = {
                    'command': 'updatenameserver',
                    'oldip': oldip,
                    'newip': newip,
                    'ns': nameserver,
                }
                try:
                    response = requests.post(
                        enom_url, params={**params, **enom_credentials})
                    response_dict = xmltodict.parse(response.content)[
                        'interface-response']
                except requests.exceptions.RequestException as e:
                    return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

                return Response(response_dict, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required: nameserver, old_ip, new_ip'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    # Delete custom nameservers in Enom

    def delete(self, request, nameserver=None):
        try:
            if (nameserver):
                params = {
                    'command': 'deletenameserver',
                    'ns': nameserver,
                }
                try:
                    response = requests.post(
                        enom_url, params={**params, **enom_credentials})
                    response_dict = xmltodict.parse(response.content)[
                        'interface-response']
                except requests.exceptions.RequestException as e:
                    return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

                return Response(response_dict, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'The following parameters are required: nameserver'}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class EnomDomainUpdaterAPIView(APIView):
    def get(self, request):

        params = {"command": "PE_GetDomainPricing", **enom_credentials}

        try:
            # Ge a list of all available domains in enom with its prices
            response = requests.post(enom_url, params=params)
            response_dict = xmltodict.parse(response.content)[
                'interface-response']['pricestructure']['product']

            # create a DataFrame with the TLD enom list
            enom_pricing_df = pd.DataFrame(response_dict)

            # Convert 'registerprice' column to numeric type
            enom_pricing_df['registerprice'] = pd.to_numeric(
                enom_pricing_df['registerprice'], errors='coerce')

            enom_pricing_df['renewprice'] = pd.to_numeric(
                enom_pricing_df['renewprice'], errors='coerce')

            enom_pricing_df['transferprice'] = pd.to_numeric(
                enom_pricing_df['transferprice'], errors='coerce')

            # update register, transfer and renew price to add 35%
            enom_pricing_df['registerprice'] = round(enom_pricing_df['registerprice'] +
                                                     (enom_pricing_df['registerprice'] * 0.30), 2)

            enom_pricing_df['renewprice'] = round(enom_pricing_df['renewprice'] +
                                                  (enom_pricing_df['renewprice'] * 0.30), 2)

            enom_pricing_df['transferprice'] = round(enom_pricing_df['transferprice'] +
                                                     (enom_pricing_df['transferprice'] * 0.30), 2)

            # Add a dot at the begining of the tld in enom dataframes to compare it with the whmcs tld dataframe
            enom_pricing_df['tld'] = '.' + enom_pricing_df['tld']
            enom_pricing_df.rename(columns={'tld': 'extension'}, inplace=True)

            newTlds = whmcs.insertNewTldsInTblDomainPricing(enom_pricing_df)
            newPricing = whmcs.createDomainPriceInTblDomainpricing(
                enom_pricing_df)
            updatedPrices = whmcs.updatedDomainPricingInTblDomainPricing(
                enom_pricing_df)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        result = {
            'new_tlds_added': newTlds,
            'new_prices_added': newPricing,
            "updated_prices": updatedPrices
        }

        return Response(result, status=status.HTTP_200_OK)


class WHMCSApiActionsAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def perform_request(self, query_params):
        try:
            data = whmcs.customRequest(query_params)
            if 'error' in data:
                return Response(data, status=status.HTTP_200_OK)
            return Response(data, status=status.HTTP_200_OK)
        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        query_params = parse_qs(request.META['QUERY_STRING'])
        query_params = self.clean_query_params(query_params)
        return self.perform_request(query_params)

    def post(self, request):
        query_params = request.data
        return self.perform_request(query_params)

    def clean_query_params(self, query_params):
        cleaned_params = {}
        for key, values in query_params.items():
            if len(values) == 1:
                cleaned_params[key] = values[0]
            else:
                cleaned_params[key] = values
        return cleaned_params


class WHMCSInvoicePdfAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            result = whmcs.getInvoicePdf(request.data['invoiceId'])

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(result, status=status.HTTP_200_OK)


class DomainNameServersAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, domain_id=None):

        if (domain_id):

            try:
                domain = Tbldomains.objects.get(id=domain_id)
                hosting = Tblhosting.objects.get(domain=domain.domain)
                server = Tblservers.objects.get(id=hosting.server)

                # create nameservers dictionary
                nameservers = {
                    'nameserver1': server.nameserver1,
                    'nameserver2': server.nameserver2,
                    'nameserver3': server.nameserver3,
                    'nameserver4': server.nameserver4,
                    'nameserver5': server.nameserver5
                }

            except Tblcancelrequests.DoesNotExist:
                # Handle the case when the record is not found
                nameservers = {}
            except Exception as e:
                # Handle other exceptions
                nameservers = {}

            return Response({'nameservers': nameservers}, status=status.HTTP_200_OK)

        return Response({"message": 'domain_id parameter was not provided!'}, status=status.HTTP_400_BAD_REQUEST)


class TestwhmcsaPIvIEW(APIView):
    def get(self, request):
        try:
            params = {
                'apiUser': 'Ema',
                'ApiKey': '4fe8a65f93d34e8db1dfe12673341aca',
                'UserName': 'Ema',
                'ClientIp': '190.143.250.80',
                'Command': 'namecheap.users.getPricing',
                'ProductType': 'DOMAIN',
                'ProductCategory': 'DOMAINS',
                'ActionName': 'REGISTER'
            }
            response = requests.get(
                'https://api.sandbox.namecheap.com/xml.response', params=params)

            search_result = xmltodict.parse(response.content)
        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(search_result, status=status.HTTP_200_OK)


class NamecheapUpdateWhois(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    '''Check if the domain who is protection is enabled/disabled in namecheap. Return private or public'''

    def get(self, request, domain):

        payload = {
            'Command': 'namecheap.domains.getinfo',
            'DomainName': domain,
        }

        try:
            response = requests.post(NAMECHEAP_ENDPOINT, data={
                                     **namecheap_credentials, **payload})
            response_content = xmltodict.parse(response.content)

            if response.status_code == 200 and response_content['ApiResponse']['@Status'] == 'ERROR':
                return Response(response_content, status=status.HTTP_400_BAD_REQUEST)

            if response.status_code != 200:
                return Response({'error': 'Error retrieving domain information. Please try again.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            whoisData = response_content['ApiResponse']['CommandResponse']['DomainGetInfoResult']['Whoisguard']
            whois_guard = whoisData['@Enabled']
            whoisId = int(whoisData['ID'])

            res = {
                "whoisId": whoisId,
                "status": 'private' if whois_guard == 'True' else 'public'
            }

            return Response(res, status=status.HTTP_200_OK)

        except requests.RequestException:
            return Response({'error': 'Error during the request. Please try again.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def post(self, request):

        required_fields = ['whoisId', 'status', 'forwardedToEmail']

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data])
            return Response({'error': f'Missing required parameters: {missing_fields}'}, status=status.HTTP_400_BAD_REQUEST)

        whoisId = request.data['whoisId']
        whois_status = request.data['status']
        email = request.data['forwardedToEmail']

        command_dict = {
            'public': 'Namecheap.Whoisguard.enable',
            'private': 'Namecheap.Whoisguard.disable'
        }

        if whois_status not in command_dict:
            return Response({'error': 'Invalid status value'}, status=status.HTTP_400_BAD_REQUEST)

        command = command_dict[whois_status]

        payload = {
            'Command': command,
            'WhoisguardID': whoisId
        }

        if whois_status == 'public':
            payload['ForwardedToEmail'] = email

        try:
            response = requests.post(NAMECHEAP_ENDPOINT, data={
                                     **namecheap_credentials, **payload})
            response_content = xmltodict.parse(response.content)

            if response.status_code == 200 and response_content['ApiResponse']['@Status'] == 'ERROR':
                return Response({'error': 'Error updating whois information'}, status=status.HTTP_400_BAD_REQUEST)

            if response.status_code != 200:
                return Response({'error': 'Error updating whois privacy. Please try again'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            return Response({'message': 'Whois privacy updated correctly!'}, status=status.HTTP_200_OK)
        except requests.RequestException:
            return Response({'error': 'Error during the request. Please try again'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ManageDataBasesAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    @extend_schema(
        operation_id="create_cpanel_databases",
        tags=['Cpanel']
    )
    def post(self, request):
        if (request.data['serviceId'] and request.data['name']):
            serviceId = request.data['serviceId']
            name = request.data['name']

            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            # hosting.userid is the client_id of the client that owns the hosting
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            # hosting username is required prefix to database name
            db_prefix = f'{hosting.username}_'
            db_name = f'{db_prefix}{name}'

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '1', 'cpanel.function': 'create_database', 'cpanel.module': 'Mysql',
                      'cpanel.user': hosting.username, 'name': db_name}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            response = requests.post(url, params=params, headers=headers)
            new_database = response.json()

            return Response(new_database, status=status.HTTP_200_OK)

        return Response({"message": 'Database name is required'}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        operation_id="retrive_cpanel_databases",
        tags=['Cpanel']
    )
    def get(self, request,  serviceId):
        if (serviceId):
            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '1', 'cpanel.function': 'list_databases', 'cpanel.module': 'Mysql',
                      'cpanel.user': hosting.username}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            response = requests.get(url, params=params, headers=headers)
            new_database = response.json()

            return Response(new_database, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class ManageDatabasesUsersAPIVIEW(APIView):

    def post(self, request):
        if (request.data['serviceId'] and request.data['name'] and request.data['password']):
            serviceId = request.data['serviceId']
            new_user_name = request.data['name']
            new_user_password = request.data['password']

            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            # DB prefix is requeste for cpanel api
            db_prefix = f'{hosting.username}_'
            user_name = f'{db_prefix}{new_user_name}'

            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'

            params = {'api.version': '1', 'cpanel.function': 'create_user', 'cpanel.module': 'Mysql',
                      'cpanel.user': hosting.username, 'name': user_name, 'password': new_user_password}

            new_user_request = requests.get(
                url, params=params, headers=headers)
            response = new_user_request.json()

            return Response(response, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        if (request.data['serviceId'] and request.data['dbName'] and request.data['user'] and request.data['permissions']):
            serviceId = request.data['serviceId']
            input_db_name = request.data['dbName']
            user_name = request.data['user']
            permissions_list = request.data['permissions']
            permissions = ','.join(permissions_list)

            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'

            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            params = {'api.version': '3', 'cpanel.function': 'set_privileges_on_database', 'cpanel.module': 'Mysql',
                      'cpanel.user': hosting.username, 'user': user_name, 'database': input_db_name, 'privileges': permissions}

            user_assign = requests.get(url, params=params, headers=headers)
            response = user_assign.json()

            return Response(response, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request,  serviceId):
        if (serviceId):
            hosting = Tblhosting.objects.get(id=serviceId)
            server = Tblservers.objects.get(id=hosting.server)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '1', 'cpanel.function': 'list_users', 'cpanel.module': 'Mysql',
                      'cpanel.user': hosting.username}
            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            response = requests.get(url, params=params, headers=headers)
            new_database = response.json()

            return Response(new_database, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class CpanelWordPressManager(APIView):

    def get(self, request, service_id=None):
        if (service_id):

            try:
                hosting = Tblhosting.objects.get(id=service_id)
                app = request.query_params.get('app')
                self.permission_classes = [
                    IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
                self.check_permissions(request)

                endpoint = 'frontend/jupiter/softaculous/index.live.php'
                params = {'api': 'json', 'act': 'wordpress'}
                data = cpanel_user_session_request(
                    hosting, app, endpoint, params)
                request = data.json()

                if 'wordpressins' in request:
                    wordpressins = request['wordpressins']
                    return Response(wordpressins, status=status.HTTP_200_OK)
                else:
                    return Response({'error': 'No WordPress instances found'}, status=status.HTTP_404_NOT_FOUND)

            except requests.RequestException:
                return Response({'error': 'Error during the request. Please try again'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request, service_id=None):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            app = request.query_params.get('app')
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            data = {
                # prefixed
                'softsubmit': 'Install',
                'tab': 'install',
                'language': 'en',
                'sets_name[]': 'set-name',
                'softproto': '1',
                'softbranch': '26',

                # inputs
                'softdomain': request.data['softdomain'],
                'softdirectory': request.data['softdirectory'],
                'softdb': request.data['softdb'],
                'dbprefix': request.data['dbprefix'],
                'admin_username':  request.data['admin_username'],
                'admin_pass': request.data['admin_pass'],
                'admin_email': request.data['admin_email'],
                'site_name': request.data['site_name'],
                'site_desc': request.data['site_desc'],
            }

            endpoint = 'frontend/jupiter/softaculous/index.live.php?act=software&tab=install&jsnohf=1&soft=26&multi_ver=1'

            data = cpanel_user_session_request(
                hosting, app, endpoint, None, 'post', data)

            decode_response = data.content.decode('UTF-8')

            if not 'successfully installed' in decode_response:
                return Response({"message": 'Error during wordpress install'}, status=status.HTTP_400_BAD_REQUEST)

            return Response({"message": 'Install success'}, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, service_id=None):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            app = request.query_params.get('app')
            instanceId = request.data['insid']
            randomKey = ''.join(secrets.choice(
                string.ascii_letters + string.digits) for _ in range(32))

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            endpoint = 'frontend/jupiter/softaculous/index.live.php'
            params = {
                'api': 'json',
                'act': 'sign_on',
                'insid': instanceId,
                'autoid': randomKey
            }

            data = cpanel_user_session_request(hosting, app, endpoint, params)
            responde = data.json()

            return Response(responde, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class CpanelWordPressStaginInstance(APIView):

    def post(self, request, service_id=None):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            app = request.query_params.get('app')
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)
            insId = request.data['insid']

            data = {
                # prefixed
                'softsubmit': 'Clone',
                'softproto': 1,
                'stagingins': 'Create Staging',

                # inputs
                'softdomain': request.data['softdomain'],
                'softdirectory': request.data['softdirectory'],
                'softdb': request.data['softdb']
            }

            endpoint = f'frontend/jupiter/softaculous/index.live.php?act=staging&insid={insId}&api=json&jsnohf=1&soft=26&multi_ver=1'
            method = 'post'

            if request.data['no_search_engine']:
                data['no_search_engine'] = 'off'

            if request.data['site_name']:
                data['site_name'] = request.data['site_name']

            response = cpanel_user_session_request(
                hosting, app, endpoint, None, method, data)
            data = response.json()

            return Response(data, status=status.HTTP_200_OK)

        return Response({'message': 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class CpanelDomains(APIView):

    def get(self, request, service_id):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            server = Tblservers.objects.get(id=hosting.server)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            url = f'https://{server.hostname}:2087/json-api/uapi_cpanel'
            params = {'api.version': '3', 'cpanel.function': 'list_domains', 'cpanel.module': 'DomainInfo',
                      'cpanel.user': hosting.username}

            # accesshash is the API key
            headers = {
                'Authorization': f'whm {server.username}:{server.accesshash}'}

            response = requests.get(url, params=params, headers=headers)
            domains = response.json()

            return Response(domains, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


class CancelWhmcsOrder(APIView):

    def post(self, request):

        orderId = request.data.get('orderId', None)
        clientId = request.data.get('clientId', None)

        if orderId and clientId:

            self.permission_classes = [
                IsAuthenticated, HasPermission('orders', clientId)]
            self.check_permissions(request)

            cancel_response = whmcs.cancel_order(orderId)

            if cancel_response.get('result') == 'success':
                return Response({"message": "The order has been cancelled successfully!"})
            else:
                return Response({"message": "Error deleting the order. Please try again"})

        return Response({"message": 'Required parameters: orderId, clientId'}, status=status.HTTP_400_BAD_REQUEST)


class ClientDashboardMetric(APIView):

    def get(self, request, client_id=None):

        self.permission_classes = [
            IsAuthenticated, HasPermission('products', client_id)]
        self.check_permissions(request)

        product_subquery = Tblproducts.objects.filter(
            id=OuterRef('packageid'))

        # Get the total amount of client services: hosting, vps
        total_client_services = Tblhosting.objects.annotate(
            product_type=Subquery(product_subquery.values('type')),
            product_name=Subquery(product_subquery.values('name'))
        ).filter(
            userid=client_id,
            domainstatus='active',
            product_type__in=['hostingaccount', 'server']
        ).count()

        open_tickets = Tbltickets.objects.filter(
            userid=client_id, status='Open').count()

        active_domains = Tbldomains.objects.filter(
            userid=client_id, status='Active').count()

        unpaid_invoices = Tblinvoices.objects.filter(
            userid=client_id, status='Unpaid').aggregate(count=Count('id'), total_amount=Sum('total'))

        count_unpaid_invoices = unpaid_invoices['count']
        total_amount_unpaid = unpaid_invoices['total_amount']

        user_metrics = {
            'active_services':  total_client_services
        }

        user_metrics = {
            'active_services': total_client_services,
            'open_tickets': open_tickets,
            'active_domains': active_domains,
            'unpaid_invoices': count_unpaid_invoices,
            'amount_unpaid': total_amount_unpaid
        }

        return Response(user_metrics, status=status.HTTP_200_OK)


class ClientOrders(APIView):

    def get(self, request, client_id):

        order_status = request.query_params.get('status', 'pending')

        self.permission_classes = [
            IsAuthenticated, HasPermission('orders', client_id)]
        self.check_permissions(request)

        try:
            response = whmcs.getClientOrders(
                userId=client_id, status=order_status)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(response, status=status.HTTP_200_OK)


class ClientOrderDetail(APIView):

    def get(self, request, id):

        try:
            order = Tblorders.objects.get(id=id)
        except Tblorders.DoesNotExist:
            return Response({"error": 'No order found'}, status=status.HTTP_404_BAD_REQUEST)

        self.permission_classes = [
            IsAuthenticated, HasPermission('orders', order.userid)]
        self.check_permissions(request)

        try:
            response = whmcs.getClientOrders(orderId=id)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(response, status=status.HTTP_200_OK)


class ClientInvoices(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission('invoices')]

    def get(self, request, client_id):

        try:
            invoices_data = whmcs.getClientInvoices(client_id)

            if invoices_data.get('result') != 'success':
                return Response({"error": "Error fetching invoices from WHMCS"}, status=status.HTTP_400_BAD_REQUEST)

            if invoices_data['invoices']:
                # Filer invoices with draft 'Draft'
                filtered_invoices = [
                    invoice for invoice in invoices_data['invoices']['invoice'] if invoice['status'] != 'Draft']

                # calculate the new total result
                total_results = len(filtered_invoices)

                # update the total result with the new filtered invoices
                invoices_data['invoices']['invoice'] = filtered_invoices
                invoices_data['totalresults'] = total_results
                invoices_data['numreturned'] = total_results

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(invoices_data, status=status.HTTP_200_OK)


class ClientSingleInvoice(APIView):

    def get(self, request, id):

        try:
            invoice = Tblinvoices.objects.get(id=id)
        except Tblinvoices.DoesNotExist:
            return Response({"error": 'No invoice found'}, status=status.HTTP_404_BAD_REQUEST)

        self.permission_classes = [
            IsAuthenticated, HasPermission('invoices', invoice.userid)]
        self.check_permissions(request)

        try:
            response = whmcs.getClientSingleInvoice(id)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(response, status=status.HTTP_200_OK)


class CpanelPackageInfo(APIView):

    def get(self, request, service_id=None):
        if (service_id):
            hosting = Tblhosting.objects.get(id=service_id)
            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', hosting.userid)]
            self.check_permissions(request)

            app = request.query_params.get('app')
            endpoint = 'execute/Variables/get_user_information'

            data = cpanel_user_session_request(hosting, app, endpoint)
            response = data.json()
            return Response(response, status=status.HTTP_200_OK)

        return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
def get_product_pricing(request):

    # Group Ids of the products in WHMCS
    product_gids = [SINGLE_HOSTING_GID, BUNDLE_HOSTING_GID, VPS_GID]

    placeholders = ','.join(['%s'] * len(product_gids))

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT 
                tblproductgroups.name AS group_name, 
                tblproducts.type, 
                tblproducts.name, 
                tblproducts.gid,
                tblproducts.description,
                tblpricing.relid,
                JSON_ARRAYAGG(
                    JSON_OBJECT(
                        'currency', JSON_OBJECT('prefix', tblcurrencies.prefix, 'suffix', tblcurrencies.suffix), 
                        'monthly', tblpricing.monthly, 
                        'annualy', tblpricing.annually
                    )
                ) AS pricing
            FROM tblproductgroups
            LEFT JOIN tblproducts ON tblproductgroups.id = tblproducts.gid
            LEFT JOIN tblpricing ON tblproducts.id = tblpricing.relid
            LEFT JOIN tblcurrencies ON tblpricing.currency = tblcurrencies.id
            WHERE tblproductgroups.id IN ({})
            AND tblpricing.type = 'product'
            GROUP BY tblpricing.relid
        """.format(placeholders), product_gids)

        # Get results
        columns = [col[0] for col in cursor.description]

        # convert results to dictionaries
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # decode JSON into columna 'pricing'
        for result in results:
            pricing_list = json.loads(result['pricing'])
            result['pricing'] = pricing_list

        results.sort(key=lambda x: x['gid'])

        # Group results by gid key
        grouped_results = []
        for key, group in itertools.groupby(results, key=lambda x: x['gid']):
            group_list = list(group)

            if key == int(SINGLE_HOSTING_GID):
                title = 'Hosting'
            elif key == int(BUNDLE_HOSTING_GID):
                title = 'Hosting Bundles'
            elif key == int(VPS_GID):
                title = 'VPS    '
            else:
                title = 'other'

            grouped_results.append({
                'gid': key,
                'product_name': title,
                'options': group_list
            })

        return Response(grouped_results, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def web_mail_single_sign_on(request, service_id):
    if service_id:
        hosting = Tblhosting.objects.get(id=service_id)
        server = Tblservers.objects.get(id=hosting.server)
        email = request.query_params.get('email')

        has_manage_domain_permission = HasPermission(
            'managedomains', hosting.userid).user_has_permission(request.user, 'managedomains', hosting.userid)

        if not has_manage_domain_permission:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        url = f'https://{server.hostname}:2087/json-api/create_user_session'
        params = {'api.version': '1',
                  'user': email, 'service': 'webmaild'}
        headers = {
            'Authorization': f'whm {server.username}:{server.accesshash}'}

        response = requests.get(url, params=params, headers=headers)
        singleSignOnData = response.json()

        return Response(data=singleSignOnData, status=status.HTTP_200_OK)

    return Response({"message": 'ServiceId is required'}, status=status.HTTP_400_BAD_REQUEST)
