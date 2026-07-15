import time
import requests
import datetime
from . import managedns
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from apps.emailsender.api import sendgrind
from apps.whmcpanel.api import whmcs
from apps.whmcpanel.models import Tbldomains
from django.db import connection, DatabaseError
from apps.whmcsuser.models import (
    TbluserInvites,
    Tblusers,
    TblusersClients,
    Tblclients,
    Tbldomainsadditionalfields,
)
from apps.emailsender.api.serializers import UserInvitesSerializer
from apps.whmcpanel.models import Tblhosting
from rest_framework.decorators import api_view, permission_classes
from apps.whmcpanel.api.serializers import ClientHostingSerializer, CreditCardSerializer
from django_cognito_jwt import JSONWebTokenAuthentication
from django.utils import timezone
from . import enom
from apps.domain.models import Tblsslorders, ServiceSubdomains, AutoSubdomains
import pandas as pd
import json
from django.db.models import Q
from permissions.PermissionGuard import HasPermission
from .serializers import AutoSubdomainsSerializer, ServiceSubdomainsSerializer
import environ
import xmltodict

env = environ.Env()
environ.Env.read_env()

# Namecheap
NAMECHEAP_ENDPOINT = env("NAMECHEAP_ENDPOINT")
NAMECHEAP_API_USER = env("NAMECHEAP_API_USER")
NAMECHEAP_API_KEY = env("NAMECHEAP_API_KEY")
NAMECHEAP_CLIENT_IP = env("NAMECHEAP_CLIENT_IP")


namecheap_credentials = {
    "ApiUser": NAMECHEAP_API_USER,
    "ApiKey": NAMECHEAP_API_KEY,
    "UserName": NAMECHEAP_API_USER,
    "ClientIp": NAMECHEAP_CLIENT_IP,
}


class BulkWHoisDomainUpdateAPIView(APIView):

    def post(self, request):

        clients = Tblclients.objects.filter(groupid=1)
        client_ids = [client.id for client in clients]
        domains = Tbldomains.objects.filter(userid__in=client_ids, status="Active")

        client_list = list(clients.values())
        domain_list = list(domains.values())

        df_clients = pd.DataFrame(client_list)
        df_domains = pd.DataFrame(domain_list)

        # group domains by userid and join them with a string separated by comma, Ex: 'domain1.com,domain2.com,domain3.com'
        grouped_domains = (
            df_domains.groupby("userid")["id"]
            .apply(lambda x: ",".join(map(str, x)))
            .reset_index()
        )

        # Join dataframes based on customer ID
        grouped_domains = grouped_domains.rename(
            columns={"userid": "id", "id": "domain_ids"}
        )

        # Merge the dataframe Une los dataframes en base al ID del cliente
        clients_domains = pd.merge(df_clients, grouped_domains, on="id", how="left")

        # Delete client from dataframe if they don't have domains
        client_with_domains = clients_domains.dropna(subset=["domain_ids"])

        # get a csv with the domains to be updated if needed
        # client_with_domains.to_csv('clients_domains_prod.csv', index=False)

        errors = []

        # Iterate the dataframe to update the whois information for each domain:
        for index, row in client_with_domains.iterrows():

            client_data = {
                "first_Name": row["firstname"],
                "last_Name": row["lastname"],
                "organisation_Name": row["companyname"],
                "address1": row["address1"],
                "address2": row["address2"],
                "city": row["city"],
                "state": row["state"],
                "postcode": row["postcode"],
                "country": row["country"],
                "phone": row["phonenumber"],
                "email": row["email"],
            }

            # print(row['id'])

            # xml = enom.build_whois_xml_data(client_data)

            # domain_ids = row['domain_ids'].split(",")
            # for domain_id in domain_ids:
            #     response = enom.update_whois_info(xml, domain_id)
            #     if response.get('result') == 'error':
            #         errors.append({
            #             'domain_id': domain_id,
            #             'error': response,
            #             'client_id': row['id']
            #         })
            #     time.sleep(2)

        return Response(errors, status=status.HTTP_200_OK)


class SSlCertification(APIView):

    def get(self, request):

        user = request.user
        required_fields = ["orderId", "orderCreatedAt", "prodType"]

        # get query params
        orderId = request.query_params.get("orderId", None)
        orderCreatedAt = request.query_params.get("orderCreatedAt", None)
        ProdType = request.query_params.get("prodType", None)
        client_id = ""

        # Verificar si los campos requeridos están presentes en los parámetros de la URL
        if not all(param is not None for param in [orderId, orderCreatedAt]):
            missing_fields = ", ".join(
                [
                    field
                    for field, param in zip(required_fields, [orderId, orderCreatedAt])
                    if param is None
                ]
            )
            return Response(
                {"error": f"Missing required parameters: {missing_fields}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ssl = Tblsslorders.objects.get(remoteid=orderId)
            client_id = ssl.userid

            self.permission_classes = [
                IsAuthenticated,
                HasPermission("domains", client_id),
            ]
            self.check_permissions(request)

        except Tblsslorders.DoesNotExist:
            return Response(
                {"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND
            )

        try:
            data = enom.get_cert_id(orderId, orderCreatedAt)

            if data:
                data["server_options"] = enom.get_cert_type(data["ProdType"])

            return Response(data, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request):

        data = request.data
        ssl_id = data.get("sslId", None)

        if ssl_id is None:
            return Response(
                {"error": " Bad request, missing parameter: sslId"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ssl = Tblsslorders.objects.get(id=ssl_id)
            client_id = ssl.userid

            self.permission_classes = [
                IsAuthenticated,
                HasPermission("managedomains", client_id),
            ]
            self.check_permissions(request)

        except Tblsslorders.DoesNotExist:
            return Response(
                {"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND
            )

        new_dict = {}
        # Copy the data of admin for tech and billing
        for key, value in data.items():
            if key.startswith("Admin"):
                new_key = key.replace("Admin", "Billing")
                new_dict[new_key] = value

                new_key = key.replace("Admin", "Tech")
                new_dict[new_key] = value

        new_dict = {**new_dict, **data}

        response = enom.configure_ssl_cert(new_dict)

        if int(response["ErrCount"]) > 0:
            return Response(
                {"error": response["errors"]}, status=status.HTTP_400_BAD_REQUEST
            )

        config_data = {
            "serverType": data["WebServerType"],
            "csr": data["CSR"],
            "firstname": data["AdminFName"],
            "lastname": data["AdminLName"],
            "orgname": data["AdminOrgName"],
            "jobtitle": data["AdminJobTitle"],
            "email": data["AdminEmailAddress"],
            "address1": data["AdminAddress1"],
            "address2": data["AdminAddress2"],
            "city": data["AdminCity"],
            "state": data["AdminState"],
            "postcode": data["AdminPostalCode"],
            "country": data["AdminCountry"],
            "phonenumber": data["AdminPhone"],
        }

        config_data = json.dumps(config_data)

        ssl_db = Tblsslorders.objects.filter(id=data["sslId"]).update(
            configdata=config_data
        )

        return Response(response, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated, HasPermission("domains")])
def client_ssl_certs(request, client_id=None):

    if client_id is None:
        return Response(
            {"error": "client_id query parameter required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with connection.cursor() as cursor:
        # Ejecuta tu consulta SQL
        cursor.execute(
            """
            SELECT tblsslorders.*, tblhosting.domain, tblhosting.nextduedate, tblproducts.name, COALESCE(tblcancelrequests.date, '') AS cancel_date,
            tblhosting.firstpaymentamount,  tblhosting.billingcycle, tblhosting.nextduedate
            FROM tblsslorders
            LEFT JOIN tblhosting ON tblsslorders.serviceid = tblhosting.id
            LEFT JOIN tblproducts ON tblhosting.packageid = tblproducts.id
            LEFT JOIN tblcancelrequests on tblsslorders.serviceid = tblcancelrequests.relid
            WHERE tblsslorders.userid = %s

        """,
            [client_id],
        )

        # Get results
        columns = [col[0] for col in cursor.description]

        # convert results to dictionaries
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return Response(results, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def set_approver_email(request):

    certId = request.data.get("certId", None)
    approverEmail = request.data.get("approverEmail", None)
    sslId = request.data.get("sslId", None)

    # Get ssl register from tblssorders table
    ssl_obj = Tblsslorders.objects.get(id=sslId)

    has_manage_domain_permission = HasPermission(
        "managedomains", ssl_obj.userid
    ).user_has_permission(request.user, "managedomains", ssl_obj.userid)

    if not has_manage_domain_permission:
        return Response(
            {"error": "Permission denied"}, status=status.HTTP_403_FORBIDDEN
        )

    if certId is None or approverEmail is None or sslId is None:
        return Response(
            {"error": "certId, approverEmail, sslId parameters are required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    response = enom.send_approver_email(
        {"CertID": certId, "ApproverEmail": approverEmail}
    )

    if int(response["ErrCount"]) > 0:
        return Response(
            {"error": response["errors"]}, status=status.HTTP_400_BAD_REQUEST
        )

    if response["Success"] == "True":
        Tblsslorders.objects.filter(id=sslId).update(
            status="Configuration Submitted",
            completiondate=datetime.datetime.now(),
            updated_at=datetime.datetime.now(),
        )

    return Response("ssl approver email set", status=status.HTTP_200_OK)


class DomainDNSrecordAPIView(APIView):

    def get_domain(self, request, domainId):
        domain = Tbldomains.objects.get(id=domainId)
        client_id = domain.userid

        self.permission_classes = [
            IsAuthenticated,
            HasPermission("managedomains", client_id),
        ]
        self.check_permissions(request)

        return domain

    # Get te DNS records for a domain. id here is the WHMCS tbldomains id
    def get(self, request, id=None):
        try:
            domain = self.get_domain(request, id)
            domain_name = domain.domain
            dns_data = managedns.get_zone(domain_name)

            return Response(dns_data, status=status.HTTP_200_OK)

        except Tbldomains.DoesNotExist:
            return Response(
                {"error": "Domain not found"}, status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    # Create DNS records. Id here is the zone_id of the zone in cloudflare
    def post(self, request, id=None):
        try:
            if "domainId" not in request.data:
                raise Exception("domainId parameter is required")

            record = request.data

            self.get_domain(request, request.data["domainId"])

            dns_data = managedns.create_record(id, record)
            return Response(dns_data, status=status.HTTP_200_OK)

        except Tbldomains.DoesNotExist:
            return Response(
                {"error": "Domain not found"}, status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    # The id here is the zone_id of the zone in cloudflare
    def patch(self, request, id=None):
        try:
            if "domainId" not in request.data:
                raise Exception("domainId parameter is required")

            if "record_id" not in request.data:
                raise Exception("record_id parameter is required")

            zone_id = id

            record = request.data

            self.get_domain(request, request.data["domainId"])

            dns_data = managedns.update_record(zone_id, record)
            return Response(dns_data, status=status.HTTP_200_OK)

        except Tbldomains.DoesNotExist:
            return Response(
                {"error": "Domain not found"}, status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    # The id here is the zone_id of the record in cloudflare
    def delete(self, request, id=None):
        try:
            if "domainId" not in request.data:
                raise Exception("domainId parameter is required")

            if "record_id" not in request.data:
                raise Exception("record_id parameter is required")

            zone_id = id
            record_id = request.data["record_id"]

            self.get_domain(request, request.data["domainId"])

            dns_data = managedns.delete_record(zone_id, record_id)
            return Response(dns_data, status=status.HTTP_200_OK)

        except Tbldomains.DoesNotExist:
            return Response(
                {"error": "Domain not found"}, status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ServiceSubdomainsAPIView(APIView):
    def get(self, request, serviceid=None):
        if serviceid is not None:
            try:
                service_subdomain = ServiceSubdomains.objects.get(serviceid=serviceid)

                server = Tblhosting.objects.get(id=serviceid)
                client_id = server.userid

                self.permission_classes = [
                    IsAuthenticated,
                    HasPermission("managedomains", client_id),
                ]
                self.check_permissions(request)

                serializer = ServiceSubdomainsSerializer(service_subdomain)
                return Response(serializer.data)
            except ServiceSubdomains.DoesNotExist:
                return Response({}, status=status.HTTP_200_OK)
        else:
            return Response(
                "Error: service Id parameter is required",
                status=status.HTTP_400_BAD_REQUEST,
            )


class AutosubdomainsAPIView(APIView):
    def delete(self, request, subdomainid):
        try:
            service_subdomains = ServiceSubdomains.objects.get(
                autosubdomainid=subdomainid
            )

            service_subdomains_serializer = ServiceSubdomainsSerializer(
                service_subdomains
            )

            subdomain = service_subdomains_serializer.data
            client_id = Tblhosting.objects.get(id=subdomain["serviceid"]).userid

            self.permission_classes = [
                IsAuthenticated,
                HasPermission("managedomains", client_id),
            ]
            self.check_permissions(request)

            auto_subdomain = AutoSubdomains.objects.get(id=subdomainid)

            # delete de A record in cloudflare of the subdomain
            managedns.delete_record(
                auto_subdomain.zone_id.hex, auto_subdomain.record_id.hex
            )

            # delete de subdomain in the database
            auto_subdomain.delete()

            return Response(
                {"message": "subdomain deleted successfully!"},
                status=status.HTTP_200_OK,
            )
        except ServiceSubdomains.DoesNotExist:
            return Response(
                {"message": "subdomain in service does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            return Response(
                {"message": "Error deleting the subdomain. pLease try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def set_app_attribute(request):
    domain_id = request.data.get("domainId", None)

    # Verificar si el dominio existe
    try:
        domain = Tbldomains.objects.get(id=domain_id)
        domainadditionalfield = Tbldomainsadditionalfields.objects.get(
            domainid=domain.id
        )

    except Tbldomainsadditionalfields.DoesNotExist:
        return Response({"error": "Domain not found"}, status=status.HTTP_404_NOT_FOUND)

    has_manage_domain_permission = HasPermission(
        "managedomains", domain.userid
    ).user_has_permission(request.user, "managedomains", domain.userid)

    if not has_manage_domain_permission:
        return Response(
            {"error": "Permission denied"}, status=status.HTTP_403_FORBIDDEN
        )

    domainadditionalfield.value = "on"
    domainadditionalfield.save()

    return Response(".APP attribute save", status=status.HTTP_200_OK)


class SearchProductByDomainAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, domain=None):
        if domain is None:
            return Response(
                "Error: domain parameter is required",
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:

            client_services, client_domains = self._fetch_invited_accounts(
                request.user.userid, request.user.client_id
            )

            with connection.cursor() as cursor:
                services = self._fetch_services(cursor, domain, client_services)
                domains = self._fetch_domains(cursor, domain, client_domains)

                services_and_domains = self._merge_and_sort_results(services, domains)

                return Response(services_and_domains, status=status.HTTP_200_OK)
        except DatabaseError as e:
            return Response(
                {"error": "Database error occurred", "details": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def _fetch_services(self, cursor, domain, user_ids_tuple):
        cursor.execute(
            """
                SELECT service.id, service.userid, service.domain, tblproducts.servertype, tblclients.firstname, tblclients.lastname, tblclients.companyname,
                   CASE
                       WHEN tblproducts.servertype = 'virtualizor' THEN (
                           SELECT cfv.value
                           FROM tblcustomfieldsvalues cfv
                           JOIN tblcustomfields cf ON cfv.fieldid = cf.id
                           WHERE cfv.relid = service.id AND cf.fieldname = 'vpsid'
                       )
                       ELSE NULL
                   END AS vpsid
            FROM tblhosting AS service
            LEFT JOIN tblproducts ON service.packageid = tblproducts.id
            LEFT JOIN tblclients ON service.userid = tblclients.id
            WHERE service.domain LIKE %s
            AND service.domainstatus = 'Active'
            AND service.userid IN %s
            AND service.server != 0;
        """,
            [f"%{domain}%", user_ids_tuple],
        )

        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

        for item in results:
            if item["servertype"] == "cpanel":
                item["type"] = "hosting"
                del item["vpsid"]

            elif (
                item["servertype"] == "virtualizor"
                or item["servertype"] == "OpenNebulaTenants"
            ):
                item["type"] = "vps"

            else:
                item["type"] = "unknown"

            del item["servertype"]
            del item["userid"]

        return results

    def _fetch_domains(self, cursor, domain, user_ids_tuple):
        cursor.execute(
            """
            SELECT domain.id, domain.userid, domain.domain, tblclients.firstname, tblclients.lastname, tblclients.companyname
            FROM tbldomains AS domain
            LEFT JOIN tblclients ON domain.userid = tblclients.id
            WHERE domain LIKE %s
            AND domain.status = 'Active'
            AND userid IN %s
        """,
            [f"%{domain}%", user_ids_tuple],
        )

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row), type="domain") for row in cursor.fetchall()]

    # Get the accounts where the user was been invited and has permissions to view or manage de services/domains

    def _fetch_invited_accounts(self, user_id, client_id):
        """
        return:
        client_services: Ids of the user clients accounts where the user is invited and has product or manageproducts permission
        client_domains: Ids of the user clients accounts where the user is invited and has domains permission
        """

        with_service_permission = [client_id]
        with_domain_permission = [client_id]

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT invites.auth_user_id, invites.client_id, invites.permissions
                FROM tblusers_clients as invites
                WHERE invites.auth_user_id=%s
                AND NOT owner = 1
            """,
                [user_id],
            )

            columns = [col[0] for col in cursor.description]

            # convert results to dictionaries
            received_invitations = [
                dict(zip(columns, row)) for row in cursor.fetchall()
            ]

            if received_invitations and len(received_invitations) > 0:

                for item in received_invitations:
                    invite_client_id = item["client_id"]
                    permissions = item["permissions"]

                    if "products" in permissions or "manageproducts" in permissions:
                        with_service_permission.append(invite_client_id)

                    if "domains" in permissions:
                        with_domain_permission.append(invite_client_id)

            client_services = tuple(with_service_permission)
            client_domains = tuple(with_domain_permission)

            return client_services, client_domains

    def _merge_and_sort_results(self, services, domains):
        sorted_services = sorted(services, key=lambda x: x["type"])
        all_results = sorted_services + domains
        return all_results


class ClientSupportServiceAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("products")]

    def get(self, request, client_id=None):

        if client_id:
            with connection.cursor() as cursor:

                cursor.execute(
                    """
                        SELECT tblhosting.id, tblhosting.domain, tblhosting.domainstatus AS status,
                        tblproducts.name AS product_name
                        FROM tblhosting
                        LEFT JOIN tblproducts ON tblhosting.packageid = tblproducts.id
                        WHERE tblhosting.userid = %s
                        ORDER BY (tblhosting.domainstatus = 'active') DESC
                    """,
                    [client_id],
                )

                # Get results
                columns = [col[0] for col in cursor.description]

                # convert results to dictionaries
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]

                return Response(results, status=status.HTTP_200_OK)

        return Response(
            {"message": "client_id parameter was not provided"},
            status=status.HTTP_400_BAD_REQUEST,
        )


class ClientDomainsView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("domains")]

    def get(self, request, client_id=None):

        try:
            limit = int(request.query_params.get("limitnum", 50))
            if client_id:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT DISTINCT
                            d.domain AS domainname,
                            COALESCE(d.expirydate, '0000-00-00') AS expirydate,
                            d.donotrenew,
                            d.id,
                            d.status
                        FROM
                            tbldomains AS d
                        WHERE
                            d.userid = %s
                        LIMIT %s
                    """,
                        [client_id, limit],
                    )

                    columns = [col[0] for col in cursor.description]
                    results = [dict(zip(columns, row)) for row in cursor.fetchall()]

                response = {
                    "clientid": client_id,
                    "domainid": "",
                    "domains": {"domain": results},
                    "numreturned": len(results),
                    "result": "success",
                    "startnumber": 0,
                    "totalresults": len(results),
                }

            return Response(response, status=status.HTTP_200_OK)

        except DatabaseError as e:
            print(f"Database error occurred: {str(e)}")
            return Response(
                {"error": "A database error occurred."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        except Exception as e:
            print(f"An unexpected error occurred: {str(e)}")
            return Response(
                {"error": "An unexpected error occurred."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_domain_verification_status(request, domain):
    try:
        user_domain = Tbldomains.objects.get(domain=domain)
    except Tbldomains.DoesNotExist:
        return Response(
            {"error": "Domain not found"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    has_manage_domain_permission = HasPermission(
        "managedomains", user_domain.userid
    ).user_has_permission(request.user, "managedomains", user_domain.userid)

    if not has_manage_domain_permission:
        return Response(
            {"error": "Permission denied"}, status=status.HTTP_403_FORBIDDEN
        )

    domain_parts = domain.split(".")
    if len(domain_parts) < 2:
        return Response(
            {"error": "Invalid domain format"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if user_domain.registrar == "enom":
        response = enom.get_contact_data(
            {"TLD": domain_parts[1], "SLD": domain_parts[0]}
        )

        if int(response.get("ErrCount", 0)) > 0:
            return Response(
                {"error": response.get("errors", "Unknown error")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        response_content = response.get("GetContacts", {})
        is_verification_pending = (
            response_content.get("PendingVerification", "False") == "True"
        )
        is_verif = not is_verification_pending

    elif user_domain.registrar == "namecheap":
        payload = {
            "Command": "namecheap.domains.getinfo",
            "DomainName": domain,
        }

        response = requests.post(
            NAMECHEAP_ENDPOINT, data={**namecheap_credentials, **payload}
        )
        response_content = xmltodict.parse(response.content).get("ApiResponse", {})

        errors = response_content.get("Errors", None)
        if errors and len(errors) > 0:
            return Response(
                {"error": errors}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        command_response = response_content.get("CommandResponse", {})
        domain_info = command_response.get("DomainGetInfoResult", {}).get(
            "Whoisguard", {}
        )
        is_verif = domain_info.get("@Enabled") == "True"

    else:
        return Response(
            {"error": "Unsupported registrar"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return Response({"is_verified": is_verif}, status=status.HTTP_200_OK)
