import json
import array
import environ
import requests
import stripe
import base64
import datetime
import xmltodict
import IP2Location
import pyone
import os
import secrets
from . import carbon
from decimal import Decimal
from apps.whmcpanel.api import whmcs
from collections import defaultdict
from django.db.models import Prefetch
import pandas as pd
import xml.etree.ElementTree as ET
from django.core import serializers
from django.forms import model_to_dict
from rest_framework import generics, status
from urllib.parse import urlencode, parse_qs
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from apps.whmcpanel.models import Tblhosting, Tblservers, Tblorders
from apps.carboncompensation.models import (
    CarbonZones,
    CarbonServerZones,
    CarbonCompensations,
    CarbonReport,
    CarbonAuthToken,
    AuthorizedDomain,
)
from apps.carboncompensation.api.serializers import (
    CarbonCompensationSerializer,
    CarbonReportSerializer,
    DomainCompensationSerializer,
)
from django.db.models import Sum, Count, Q
from django.utils.formats import date_format
from django_cognito_jwt import JSONWebTokenAuthentication
from permissions.PermissionGuard import HasPermission
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from django.http import FileResponse
from io import BytesIO
from rest_framework.renderers import BaseRenderer
from . import certificate
from . import climatetrade

env = environ.Env()
environ.Env.read_env()


class MaintenanceReportsAPIView(APIView):
    def get(self, request):

        servers = Tblservers.objects.all()
        accounts = Tblhosting.objects.all()

        server_list = list(servers.values())
        account_list = list(accounts.values())

        df_servers = pd.DataFrame(server_list)
        df_accounts = pd.DataFrame(account_list)

        # Get account that are in a server
        single_accounts = df_accounts.merge(
            df_servers, left_on="server", right_on="id", how="inner"
        )

        # Select only necessary columns for accounts
        single_accounts = single_accounts[
            [
                "id_x",
                "userid",
                "server",
                "regdate",
                "domain",
                "termination_date",
                "domainstatus",
            ]
        ]

        # rename id_x column name to account_id.
        single_accounts = single_accounts.rename(columns={"id_x": "account_id"})

        whm_accounts = []  # accounts from WHM Cpanel API.
        failed_requests = []  # Account where the API call failed.

        for server in servers:
            if (
                server.hostname
                and server.username
                and server.accesshash
                and server.type == "cpanel"
            ):

                server_data = {
                    "id": server.id,
                    "name": server.name,
                    "ipaddress": server.ipaddress,
                    "hostname": server.hostname,
                }

                try:
                    whm_url = f"https://{server.hostname}:2087/json-api/listaccts?api.version=1"
                    headers = {
                        "Authorization": f"whm {server.username}:{server.accesshash}"
                    }

                    response = requests.get(url=whm_url, headers=headers)
                    data = response.json()

                    if "data" in data:
                        accounts = data["data"]["acct"]

                        if len(accounts) > 0:
                            print(f"{server.hostname} account numbers: ", len(accounts))
                            for account in accounts:
                                acc = {
                                    "user": account["user"],
                                    "domain": account["domain"],
                                    "email": account["email"],
                                    "server": server.id,
                                }
                                whm_accounts.append(acc)
                    # else:
                    #     failed_requests.append(server_data)
                except requests.exceptions.RequestException as e:
                    print(f"{server.hostname} failed the request: ", e)
                    failed_requests.append({**server_data, "error": e})

        df_whm_accounts = pd.DataFrame(whm_accounts)
        df_failed_accounts = pd.DataFrame(failed_requests)
        df_failed_accounts.to_csv("failed_accounts.csv")

        missing_servers_whmcs = df_whm_accounts[
            ~df_whm_accounts["domain"].isin(single_accounts["domain"])
        ]

        missing_servers_whmcs.to_csv("missing_servers.csv")

        print(missing_servers_whmcs)

        return Response({"report": "done"}, status=status.HTTP_200_OK)


def generar_pdf():
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    c.drawString(100, height - 100, "Hola, este es un PDF!")
    c.save()
    buffer.seek(0)
    return buffer


class PDFRenderer(BaseRenderer):
    media_type = "application/pdf"
    format = "pdf"
    charset = "utf-8"
    render_style = "binary"

    def render(self, data, media_type=None, renderer_context=None):
        return data.getvalue()


class CarbonCertificateAPIView(APIView):
    renderer_classes = (PDFRenderer,)
    # authentication_classes = (JSONWebTokenAuthentication,)
    # permission_classes = [IsAuthenticated, HasPermission('products')]

    def post(self, request):
        client_name = request.data.get("clientName", None)
        issue_date = request.data.get("issueDate", None)
        co2_unit = request.data.get("co2Unit", None)
        sdg_icons = request.data.get("sdgIcons", None)

        if client_name and issue_date and co2_unit:

            cleaned_client_name = client_name.strip().replace("null", "")

            pdf = certificate.generate_certificate(
                cleaned_client_name, issue_date, co2_unit, sdg_icons
            )
            return Response(pdf, content_type="application/pdf")
        else:
            return Response(
                {
                    "error": "The following parameters are required clientName, issueDate, co2Unit, sdgIcons"
                },
                status=status.HTTP_200_OK,
            )


class CarbonProjectsAPIVIew(APIView):
    # permission_classes = [IsAuthenticated]

    def get(self, request):

        project_ids = request.GET.get("ids", None)
        order_ids = request.GET.get("orderIds", None)
        project_type = request.GET.get("type", None)

        if project_ids is None:
            return Response(
                {"error": "ids query parameter required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        project_ids = project_ids.split(",")

        # Convert array of str ids to int
        project_ids = [int(id_str) for id_str in project_ids]

        # If the project was compensated in another platform differen front climate trade. Get the project details
        # from our custom tables
        if project_type == "custom":

            try:
                compensated_projects = CarbonCompensations.objects.filter(
                    project_id__in=project_ids
                )
                carboncompensation_serializer = CarbonCompensationSerializer(
                    compensated_projects, many=True
                )

                return Response(
                    carboncompensation_serializer.data, status=status.HTTP_200_OK
                )
            except CarbonCompensations.DoesNotExist:
                return Response()

        # If the project was compensater throught climatetrade, get the project details from their API
        orders = climatetrade.get_orders()

        if orders is None:
            return Response(
                {"error": "Error getting the projects. Please try again "},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get specific projects by project ids
        selected_orders = [
            d for d in orders if d["order_items"][0]["project_code"] in project_ids
        ]

        projects = [
            {
                "order_id": order["order"]["id"],
                "project_name": order["order_items"][0]["project_name"],
                "project_code": order["order_items"][0]["project_code"],
                "compensation_date": order["order"]["created"],
                "amount": order["order_items"][0]["amount"],
                "unit": order["order_items"][0]["project_unit"],
                "country": order["order_items"][0]["country"],
                "image": order["order_items"][0]["project_thumbnail"],
                "sdg_compliances": order["order_items"][0]["sdg_compliances"],
            }
            for order in selected_orders
        ]

        # If order IDs are not provided, return projects only for 2023, since the first compensation cycle does not have Order ids
        if order_ids is None:
            projects = [
                d for d in projects if d["compensation_date"].startswith("2023")
            ]
        else:
            order_ids = order_ids.split(",")
            order_ids = [int(id_str) for id_str in order_ids]
            projects = filter(lambda d: d["order_id"] in order_ids, projects)

        return Response(projects, status=status.HTTP_200_OK)


@api_view(["GET"])
# @permission_classes([IsAuthenticated])
def project_details(request, project_id=None):

    if project_id is None:
        return Response(
            {"error": "project_id query parameter required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    project = climatetrade.get_project_details(project_id)
    details = {"id": project["id"], "description": project["description"]}

    return Response(details, status=status.HTTP_200_OK)


@api_view(["PUT"])
def generate_official_certificate(request):

    client_name = request.data.get("clientName", None)
    issue_date = request.data.get("issueDate", None)
    co2_unit = request.data.get("co2Unit", None)
    sdg_icons = request.data.get("sdgIcons", None)
    item_id = request.data.get("id", None)

    if client_name and issue_date and co2_unit:

        cleaned_client_name = client_name.strip().replace("null", "")

        pdf = certificate.generate_certificate(
            cleaned_client_name, issue_date, co2_unit, sdg_icons
        )
        url = certificate.checkOrUploadCertificate(pdf, item_id)

        return Response(url, status=status.HTTP_200_OK)
    else:
        return Response(
            {
                "error": "The following parameters are required clientName, issueDate, co2Unit, sdgIcons"
            },
            status=status.HTTP_200_OK,
        )


@api_view(["GET"])
def carbon_test(request):

    zones = CarbonZones.objects.all().values("id", "region")
    zones_list = list(zones)
    zones_df = pd.DataFrame(zones_list)

    servers = pd.read_csv("servers.csv")

    servers = servers[["id", "region"]]

    servers.rename(columns={"id": "server_id"}, inplace=True)

    zones_df.rename(columns={"id": "zone_id"}, inplace=True)

    server_zones = pd.merge(servers, zones_df, on="region")

    server_zones = server_zones[["server_id", "zone_id"]]

    # for index, row in server_zones.iterrows():
    #     # Obtener las instancias de los modelos relacionados
    #     server = Tblservers.objects.get(id=row['server_id'])
    #     zone = CarbonZones.objects.get(id=row['zone_id'])

    #     # Crear una instancia del modelo CarbonServerZones
    #     carbon_server_zone = CarbonServerZones(
    #         server=server,
    #         zone=zone
    #     )

    #     # Guardar la instancia en la base de datos
    #     carbon_server_zone.save()

    return Response({"carbon_test": "ok"}, status=status.HTTP_200_OK)


class NoAuthentication(BaseAuthentication):
    def authenticate(self, request):
        return None


class CarbonReportView(APIView):

    authentication_classes = [NoAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):
        token_value = request.data.get("token", None)
        if not token_value:
            return Response({"error": "Missing or invalid token"}, status=401)

        try:
            token = CarbonAuthToken.objects.get(token=token_value)
        except CarbonAuthToken.DoesNotExist:
            return Response({"error": "Unauthorized"}, status=403)

        serializer = CarbonReportSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        data = serializer.validated_data

        try:
            authorized_domain = AuthorizedDomain.objects.get(
                token=token, domain=data["domain"]
            )
        except AuthorizedDomain.DoesNotExist:
            return Response(
                {"error": "Domain not authorized for this token"}, status=403
            )

        carbon_grams = data["carbon_grams"]

        # Crear o actualizar el reporte
        CarbonReport.objects.update_or_create(
            authorized_domain=authorized_domain,
            month=data["month"],
            defaults={
                "visits": data["visits"],
                "carbon_grams": carbon_grams,
                "compensation_usd": data["compensation_usd"],
            },
        )

        return Response(
            {
                "message": "report created successfully",
                "compensation_usd": data["compensation_usd"],
            }
        )

    def get(self, request):
        domain_id = request.GET.get("domain_id")
        if not domain_id:
            return Response({"error": "domain_id is required"}, status=400)
        reports = CarbonReport.objects.filter(authorized_domain_id=domain_id).order_by(
            "month"
        )
        report_list = [
            {
                "id": r.id,
                "month": r.month,
                "visits": r.visits,
                "carbon_grams": r.carbon_grams,
                "compensation_usd": r.compensation_usd,
                "certificate_url": r.certificate_url,
                "reported_at": r.reported_at,
            }
            for r in reports
        ]
        return Response({"reports": report_list})


class CreateAuthTokenView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Create token or regenerate"""
        data = request.data
        client_id = data.get("client_id")

        if not client_id:
            return Response({"error": "client_id is required"}, status=400)

        old_token = CarbonAuthToken.objects.filter(client_id=client_id).first()

        token_str = secrets.token_hex(32)
        token = CarbonAuthToken.objects.create(
            user=request.user, token=token_str, client_id=client_id
        )

        if old_token:
            AuthorizedDomain.objects.filter(token=old_token).update(token=token)
            old_token.delete()

        return Response(
            {
                "id": token.id,
                "token": token.token,
                "created_at": token.created_at,
                "updated_at": token.updated_at,
            }
        )

    def get(self, request, client_id=None):
        if not client_id:
            return Response({"error": "Missing client_id"}, status=400)

        token_obj = (
            CarbonAuthToken.objects.filter(client_id=client_id)
            .order_by("-created_at")
            .first()
        )

        if not token_obj:
            return Response({"token": None})

        return Response(
            {
                "id": token_obj.id,
                "token": token_obj.token[-4:],
                "created_at": token_obj.created_at,
            }
        )

    def delete(self, request, client_id=None, token_id=None):
        if not token_id:
            return Response({"error": "Missing token id"}, status=400)
        if not client_id:
            return Response({"error": "Missing client id"}, status=400)
        try:
            token = CarbonAuthToken.objects.get(id=token_id, user=request.user)
            token.delete()
            return Response({"message": "Token deleted"}, status=204)
        except CarbonAuthToken.DoesNotExist:
            return Response(
                {"error": "Token not found or not owned by user"}, status=404
            )


class AddAuthorizedDomainsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        domains = request.data.get("domains")  # lista de strings
        client_id = request.data.get("client_id")

        if not domains:
            return Response({"error": "Missing domains"}, status=400)
        if not client_id:
            return Response({"error": "Missing client id"}, status=400)
        try:
            token = CarbonAuthToken.objects.get(client_id=client_id)

        except CarbonAuthToken.DoesNotExist:
            return Response({"error": "Invalid token or not owned by user"}, status=403)

        added = []
        skipped = []

        for domain in domains:
            obj, created = AuthorizedDomain.objects.get_or_create(
                token=token, domain=domain
            )
            if created:
                added.append(
                    {"id": obj.id, "domain": obj.domain, "added_at": obj.added_at}
                )
            else:
                skipped.append(domain)

        return Response({"added": added, "already_exists": skipped})

    def get(self, request, client_id=None):

        try:
            token = CarbonAuthToken.objects.get(client_id=client_id)
        except CarbonAuthToken.DoesNotExist:
            return Response({"domains": []})
        domains = AuthorizedDomain.objects.filter(token=token).order_by("-added_at")
        domain_list = [
            {
                "id": d.id,
                "domain": d.domain,
                "added_at": d.added_at,
            }
            for d in domains
        ]
        return Response({"domains": domain_list})

    def put(self, request):
        domain_id = request.data.get("id")
        new_domain = request.data.get("domain")
        client_id = request.data.get("client_id")

        if not domain_id or not new_domain:
            return Response({"error": "Missing id or domain"}, status=400)
        if not client_id or not new_domain:
            return Response({"error": "Missing client id"}, status=400)
        try:

            token = CarbonAuthToken.objects.get(client_id=client_id)
        except CarbonAuthToken.DoesNotExist:
            return Response({"error": "Invalid token or not owned by user"}, status=403)
        try:
            authorized_domain = AuthorizedDomain.objects.get(id=domain_id, token=token)
            authorized_domain.domain = new_domain
            authorized_domain.save()

            return Response(
                {
                    "id": authorized_domain.id,
                    "domain": authorized_domain.domain,
                }
            )
        except AuthorizedDomain.DoesNotExist:
            return Response(
                {"error": "Domain not found or not owned by user"}, status=404
            )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_domain_reports(request, client_id, domain_id):
    domain_id = domain_id
    if not domain_id:
        return Response({"error": "domain_id is required"}, status=400)
    if not client_id:
        return Response({"error": "client_id is required"}, status=400)
    try:
        token = CarbonAuthToken.objects.get(client_id=client_id)
    except CarbonAuthToken.DoesNotExist:
        return Response({"error": "Unauthorized"}, status=403)
    reports = CarbonReport.objects.filter(
        authorized_domain__token=token, authorized_domain_id=domain_id
    ).order_by("month")
    report_list = [
        {
            "id": r.id,
            "month": r.month,
            "visits": r.visits,
            "carbon_grams": r.carbon_grams,
            "compensation_usd": r.compensation_usd,
            "certificate_url": r.certificate_url,
            "reported_at": r.reported_at,
        }
        for r in reports
    ]
    return Response({"reports": report_list})


class GreenSiteValidateTokenAPIView(APIView):

    authentication_classes = [NoAuthentication]
    permission_classes = [AllowAny]

    def post(self, request):

        token_value = request.data["token"]
        print("Token received:", token_value)

        if not token_value:
            return Response(
                {"error": "Token is required"}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            token = CarbonAuthToken.objects.get(token=token_value)
            return Response(
                {
                    "valid": True,
                    "created_at": token.created_at,
                }
            )
        except CarbonAuthToken.DoesNotExist:
            return Response(
                {"valid": False, "error": "Invalid token"},
                status=status.HTTP_404_NOT_FOUND,
            )


class DomainsWithPendingReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, client_id=None):
        if not client_id:
            return Response({"error": "No client_id found for user"}, status=400)

        try:
            token = CarbonAuthToken.objects.get(client_id=client_id)
        except CarbonAuthToken.DoesNotExist:
            return Response({"error": "No token found for client"}, status=404)

        domains = AuthorizedDomain.objects.filter(token=token).prefetch_related(
            "reports"
        )

        result = []

        for domain in domains:
            reports = domain.reports.all().order_by("month")

            serialized_reports = []
            total_pending_compensation = 0
            total_compensated = 0
            total_pending = 0

            for report in reports:
                is_compensated = report.invoiceid is not None
                if not is_compensated:
                    total_pending += 1
                    total_pending_compensation += float(report.compensation_usd or 0)
                else:
                    total_compensated += 1

                serialized_reports.append(
                    {
                        "id": report.id,
                        "month": date_format(report.month, format="F Y", use_l10n=True),
                        "visits": report.visits,
                        "co2Grams": report.carbon_grams,
                        "compensationUSD": float(report.compensation_usd or 0),
                        "isCompensated": is_compensated,
                        "certificateURL": report.certificate_url,
                        "reportedAt": report.reported_at,
                    }
                )

            result.append(
                {
                    "id": str(domain.id),
                    "name": domain.domain,
                    "addedDate": date_format(
                        domain.added_at, format="F d, Y", use_l10n=True
                    ),
                    "carbonReports": serialized_reports,
                    "totalCompensatedMonths": total_compensated,
                    "totalPendingMonths": total_pending,
                    "totalPendingCompensation": round(total_pending_compensation, 6),
                }
            )

        return Response(result, status=status.HTTP_200_OK)


class CreateCarbonOrderAndInvoiceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, client_id=None):
        data = request.data  # Lista de objetos

        if not client_id or not isinstance(data, list):
            return Response({"error": "Invalid client or data"}, status=400)

        domain_ids = list(
            {str(item.get("domainId")) for item in request.data if "domainId" in item}
        )

        try:
            token = CarbonAuthToken.objects.get(client_id=client_id)
        except CarbonAuthToken.DoesNotExist:
            return Response({"error": "No token found for client"}, status=404)

        # Filtrar los dominios autorizados de este usuario y que estén en la lista recibida
        authorized_domains = AuthorizedDomain.objects.filter(
            token=token, id__in=domain_ids
        )

        authorized_domain_ids = set(str(ad.id) for ad in authorized_domains)

        # Si falta algún dominio, rechaza la petición
        if len(authorized_domain_ids) != len(domain_ids):
            return Response(
                {"error": "unauthorized domain(s) in request"},
                status=403,
            )

        # Si todo está bien, procede a obtener los CarbonReport
        report_ids = [
            item.get("reportId") for item in request.data if "reportId" in item
        ]

        carbon_reports = CarbonReport.objects.filter(
            id__in=report_ids, authorized_domain_id__in=authorized_domain_ids
        )

        create_invoice_payload = {
            "userid": client_id,
            "paymentmethod": "stripe",
            "sendinvoice": False,
        }

        order_total_amount = 0

        for idx, item in enumerate(carbon_reports, start=1):
            description = f"{item.authorized_domain.domain} - Carbon Compensation ({item.carbon_grams} g CO2) - {item.month}"
            create_invoice_payload[f"itemdescription{idx}"] = description
            create_invoice_payload[f"itemamount{idx}"] = str(item.compensation_usd)
            create_invoice_payload[f"itemtaxed{idx}"] = False
            order_total_amount += item.compensation_usd or 0

        print(create_invoice_payload)

        invoice_data = whmcs.createInvoice(create_invoice_payload)

        if invoice_data.get("result") != "success":
            return Response(
                {"error": "Failed to create invoice", "details": invoice_data},
                status=500,
            )

        invoice_id = invoice_data.get("invoiceid")

        for report in carbon_reports:
            report.invoiceid = invoice_id
            report.save(update_fields=["invoiceid"])

        greensites_pid = env("GREENSITES_PID")

        print("PID: ", greensites_pid)

        add_order_payload = {
            "clientid": client_id,
            "paymentmethod": "stripe",
            "noinvoice": True,
            "pid": [greensites_pid],
            "priceoverride": order_total_amount,
        }

        order_data = whmcs.addOrder(add_order_payload)

        if order_data.get("result") != "success":
            return Response(
                {"error": "Failed to create order", "details": order_data}, status=500
            )

        order_id = order_data.get("orderid")

        order = Tblorders.objects.get(id=order_id)
        order.invoiceid = invoice_id
        order.amount = Decimal(order_total_amount)
        order.save(update_fields=["invoiceid", "amount"])

        print(invoice_data)

        return Response(
            {"invoiceId": invoice_id, "orderId": order_id},
            status=status.HTTP_201_CREATED,
        )
