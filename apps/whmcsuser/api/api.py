from rest_framework import status
from rest_framework.decorators import api_view
from django.db import connection
import uuid
import jwt
import json
import base64
import environ
import requests
from datetime import datetime
from django.db import connection, IntegrityError
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from apps.whmcpanel.api import whmcs
from apps.whmcsuser.api.serializers import (
    UserInvitationSerializer,
    ReceivedInvitationSerializer,
)
from apps.whmcsuser.models import (
    TbluserInvites,
    TblusersClients,
    Tblclients,
    Tblusers,
    Tbladdons,
)
from apps.whmcpanel.models import Tblhosting
from permissions.PermissionGuard import HasPermission
from rest_framework.decorators import api_view, permission_classes

env = environ.Env()
# reading .env file
environ.Env.read_env()

infobip_chat_id = env("INFOBIT_CHAT_ID")
infobip_chat_secret = env("INFOBIT_CHAT_SECRET")
infobip_widget_id = env("INFOBIT_WIDGET_ID")


class UserInvitationAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, client_id=None):
        userInvitation = TbluserInvites.objects.filter(
            client_id=client_id, deleted_at__isnull=True
        )
        userInvitation_serializer = UserInvitationSerializer(userInvitation, many=True)
        return Response(userInvitation_serializer.data, status=status.HTTP_200_OK)


class ReceivedInvitationAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        owner_client = Tblusers.objects.get(email=request.user)

        # accounts were user has been invited
        accounts = []
        all_permissions = "profile,contacts,products,manageproducts,productsso,domains,managedomains,invoices,quotes,tickets,affiliates,emails,orders"

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT tblusers_clients.*, tblclients.email, tblclients.companyname, tblclients.firstname, tblclients.lastname
                FROM tblusers_clients
                LEFT JOIN tblclients ON tblusers_clients.client_id = tblclients.id
                WHERE tblusers_clients.auth_user_id=%s
            """,
                [owner_client.id],
            )
            # Get results
            columns = [col[0] for col in cursor.description]

            # convert results to dictionaries
            received_invitations = [
                dict(zip(columns, row)) for row in cursor.fetchall()
            ]

            for user in received_invitations:
                is_owner = "true" if user["owner"] == 1 else "false"
                permissions = (
                    all_permissions if user["owner"] == 1 else user["permissions"]
                )
                accounts.append(
                    {
                        "isOwner": is_owner,
                        "ownerEmail": user["email"],
                        "ownerId": user["client_id"],
                        "permissions": permissions,
                        "user_companyname": user["companyname"],
                        "firstname": user["firstname"],
                        "lastname": user["lastname"],
                    }
                )

            return Response(accounts, status=status.HTTP_200_OK)


"""Public endpoint. No authentication required. Check if the user exists in whmcs. If exists, return 'success' else return 'error'. This is to verify if the user exists when the user is creating an account in the
    frontend react app and associating the cognito account with whmcs account. Also to not try to create the account again in whmcs
"""


class UserCheckAPIView(APIView):

    def get(self, request, email):

        try:
            response = whmcs.getClient(email)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"result": response["result"]}, status=status.HTTP_200_OK)


class CreateWhmcsClient(APIView):

    def post(self, request):

        required_fields = ["firstname", "lastname", "email", "password2"]

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data]
            )
            return Response(
                {"error": f"Missing required parameters: {missing_fields}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        params = request.data

        # Check if there is a user with the same email as the client account in WHMCS, and if so, assign the new client to the existing user..
        try:
            user = Tblusers.objects.get(email=params["email"])

            if user:
                params["owner_user_id"] = user.id

        except Tblusers.DoesNotExist:
            pass

        try:
            response = whmcs.createClient(params)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"result": response["result"]}, status=status.HTTP_200_OK)


class UserSubscribeEmailMarketing(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):

        client_email = request.user.email

        subscribe = request.data.get("subscribe", None)

        if subscribe is None:
            return Response(
                {"error": "Missing required parameters: subscribe"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:

            client = Tblclients.objects.get(email=client_email)
            response = whmcs.subscribe_marketing_email(client.id, subscribe)

            if "result" in response and response["result"] == "success":
                return Response(
                    {"success": "Your email marketing preferences has been updated"},
                    status=status.HTTP_200_OK,
                )
            else:
                return Response(
                    {
                        "error": "Error updating the email marketing preferences. Please try again"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ManageUserAffiliate(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("affiliates")]

    def get(self, request, client_id):

        try:
            affiliate = whmcs.get_affiliate_data(int(client_id))

            return Response(affiliate, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class GetWhmcsClientProducts(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    # permission_classes = [IsAuthenticated, HasPermission('products')]

    def get(self, request, client_id):
        try:
            products = whmcs.get_client_products(int(client_id))

            return Response(products, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class UpgradeWhmcsClientProduct(APIView):

    def post(self, request):
        userId = request.data["userId"]

        self.permission_classes = [IsAuthenticated, HasPermission("products", userId)]
        self.check_permissions(request)

        required_fields = [
            "serviceid",
            "paymentmethod",
            "newproductid",
            "newproductbillingcycle",
        ]

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data]
            )
            return Response(
                {"error": f"Missing required parameters: {missing_fields}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        params = request.data

        try:
            upgrade = whmcs.upgrade_client_product(params)

            return Response(upgrade, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class GetClientDetails(APIView):

    def get(self, request):
        client_email = request.user

        client = Tblclients.objects.get(email=client_email)

        self.permission_classes = [IsAuthenticated, HasPermission("profile", client.id)]
        self.check_permissions(request)

        try:
            response = whmcs.getClientDetails(client.email)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({**response}, status=status.HTTP_200_OK)


class GetPublicIPAddonInfo(APIView):
    def get(self, request, addon_id):
        client_email = request.user
        client = Tblclients.objects.get(email=client_email)

        self.permission_classes = [
            IsAuthenticated,
        ]
        self.check_permissions(request)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                SELECT
                tbladdons.type,
                tbladdons.id,
                tbladdons.name,
                tbladdons.packages,
                tbladdons.description,
                    JSON_ARRAYAGG(
                        JSON_OBJECT(
                            'currency', JSON_OBJECT(
                                'prefix', tblcurrencies.prefix, 'suffix', tblcurrencies.suffix),
                            'monthly', tblpricing.monthly,
                            'annually', tblpricing.annually
                        )
                    ) AS pricing
                FROM tbladdons
                LEFT JOIN tblpricing ON tbladdons.id = tblpricing.relid
                LEFT JOIN tblcurrencies ON tblpricing.currency = tblcurrencies.id
                WHERE tbladdons.id = %s
                AND tblpricing.type = 'addon'
                """,
                    [addon_id],
                )

                columns = [col[0] for col in cursor.description]
                result = cursor.fetchone()
                available_products_addon = []

                if result:
                    addon_info = dict(zip(columns, result))

                    pricing_list = json.loads(addon_info["pricing"])
                    addon_info["pricing"] = pricing_list

                    available_products_addon = (
                        addon_info["packages"].strip(",").split(",")
                    )
                    placeholders = ",".join(["%s"] * len(available_products_addon))

                    sql_query = """
                        SELECT tblhosting.id, tblhosting.domain, tblservers.type
                        FROM tblhosting
                        JOIN tblservers ON tblhosting.server = tblservers.id
                        WHERE tblhosting.packageid IN ({})
                        AND tblhosting.userid = %s
                        AND tblhosting.domainstatus = 'Active'
                    """.format(
                        placeholders
                    )

                    params = list(available_products_addon) + [client.id]
                    cursor.execute(sql_query, params)

                    results = cursor.fetchall()
                    addon_info["available_products"] = []

                    for row in results:
                        product_info = {
                            "id": row[0],
                            "domain": row[1],
                            "server_type": row[2],
                        }
                        addon_info["available_products"].append(product_info)

                    return Response(addon_info, status=status.HTTP_200_OK)
                else:
                    return Response(
                        {"error": "Addon not found"}, status=status.HTTP_404_NOT_FOUND
                    )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ManageHostingIPAddon(APIView):
    def get(self, request, addon_id):
        client_email = request.user
        client = Tblclients.objects.get(email=client_email)

        self.permission_classes = [
            IsAuthenticated,
            HasPermission("manageproducts", client.id),
        ]
        self.check_permissions(request)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                        SELECT
                            tblhostingaddons.hostingid,
                            tblhostingaddons.addonid,
                            tblhostingaddons.name,
                            tblhostingaddons.id AS serviceaddonid,
                            tblhosting.*
                        FROM tblhostingaddons
                        INNER JOIN tblhosting ON tblhostingaddons.hostingid = tblhosting.id
                        WHERE tblhostingaddons.addonid = %s
                        AND tblhostingaddons.userid = %s
                        AND tblhostingaddons.status = 'Active'
                    """,
                    [addon_id, client.id],
                )

                columns = [col[0] for col in cursor.description]

                results_addons = [dict(zip(columns, row)) for row in cursor.fetchall()]

                return Response(results_addons, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, addon_id):
        hosting_id = request.data["hostingId"]
        client_email = request.user
        client = Tblclients.objects.get(email=client_email)

        self.permission_classes = [
            IsAuthenticated,
            HasPermission("manageproducts", client.id),
        ]
        self.check_permissions(request)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE tblhosting SET dedicatedip = '' WHERE id = %s",
                    (hosting_id,),
                )

                terminate_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cursor.execute(
                    "UPDATE tblhostingaddons SET status = 'Terminated', termination_date = %s WHERE id = %s",
                    (terminate_date, addon_id),
                )

                return Response("ok", status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ClientCreditAPIVIew(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("invoices")]

    def get(self, request, client_id):

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                   SELECT
                        tblclients.credit,
                        tblclients.currency,
                        tblcurrencies.prefix,
                        tblcurrencies.suffix
                    FROM tblclients
                    INNER JOIN tblcurrencies ON tblclients.currency = tblcurrencies.id
                    WHERE tblclients.id = %s
                """,
                    [client_id],
                )

                columns = [col[0] for col in cursor.description]
                result = cursor.fetchone()
                credit_data = dict(zip(columns, result))
                del credit_data["currency"]

                return Response(credit_data, status=status.HTTP_200_OK)

        except IntegrityError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:

            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Calculate an estimation of the client's spending


class ClientSpending(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("invoices")]

    def get(self, request, client_id):
        try:
            active_products = Tblhosting.objects.filter(
                userid=client_id, domainstatus="Active"
            )

            total_monthly = 0
            total_annually = 0

            for product in active_products:
                recurring_amount = float(product.amount)
                billing_cycle = product.billingcycle

                if billing_cycle == "Monthly":
                    total_monthly += recurring_amount
                    total_annually += recurring_amount * 12
                elif billing_cycle == "Quarterly":
                    total_annually += recurring_amount * 4
                elif billing_cycle == "Semi-Annually":
                    total_annually += recurring_amount * 2
                elif billing_cycle == "Annually":
                    total_annually += recurring_amount

            data = {
                "total_monthly": f"{total_monthly:.2f}",
                "total_annually": f"{total_annually:.2f}",
            }

            return Response(data, status=status.HTTP_200_OK)

        except Tblhosting.DoesNotExist:
            return Response(
                {
                    "total_monthly": "0.00",
                    "total_annually": "0.00",
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ChangeClientLanguage(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission("profile")]

    def put(self, request, client_id):
        new_language = request.data.get("language")

        if new_language == "es":
            new_language = "spanish"
        else:
            new_language = "english"

        if not new_language:
            return Response(
                {"error": "Language is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE tblclients
                    SET language = %s
                    WHERE id = %s
                """,
                    [new_language, client_id],
                )

                if cursor.rowcount == 0:
                    return Response(
                        {"error": "Client not found"}, status=status.HTTP_404_NOT_FOUND
                    )

                return Response(
                    {"message": "Language updated successfully"},
                    status=status.HTTP_200_OK,
                )

        except IntegrityError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class TranslatedProducts(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        gid = request.query_params.get("gid")

        if gid is None:
            return Response(
                {"error": "Group id is require"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            language = request.query_params.get("language", "english")

            if isinstance(gid, str):
                gid_list = tuple(map(int, gid.split(",")))
            elif isinstance(gid, list):
                gid_list = tuple(gid)
            else:
                gid_list = (gid,)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                WITH product_info AS (
                    SELECT
                        p.id AS product_id,
                        p.description,
                        p.gid,
                        p.servertype AS module,
                        p.name,
                        p.paytype,
                        p.id AS pid,
                        p.slug,
                        p.type,
                        c.id AS option_id,
                        c.optionname AS option_name,
                        os.id AS sub_option_id,
                        os.optionname AS sub_option_name,
                        dt.translation AS translated_description,
                        s.noc AS country_code
                    FROM
                        tblproducts p
                    LEFT JOIN
                        tblproductconfiglinks pcl ON p.id = pcl.pid
                    LEFT JOIN
                        tblproductconfigoptions c ON pcl.gid = c.gid
                    LEFT JOIN
                        tblproductconfigoptionssub os ON c.id = os.configid
                    LEFT JOIN
                        tblservergroupsrel sgr on p.servergroup = sgr.groupid
                    LEFT JOIN 
                        tblservers s on sgr.serverid = s.id
                    LEFT JOIN
                        tbldynamic_translations dt ON p.id = dt.related_id
                        AND dt.related_type = 'product.{id}.description'
                        AND dt.language = %s
                    WHERE
                        p.gid IN %s
                ),
                product_pricing AS (
                    SELECT
                        pr.relid,
                        JSON_ARRAYAGG(
                            JSON_OBJECT(
                                'currency_code', curr.code,
                                'prefix', curr.prefix,
                                'suffix', curr.suffix,
                                'msetupfee', CAST(pr.msetupfee AS CHAR),
                                'qsetupfee', CAST(pr.qsetupfee AS CHAR),
                                'ssetupfee', CAST(pr.ssetupfee AS CHAR),
                                'asetupfee', CAST(pr.asetupfee AS CHAR),
                                'bsetupfee', CAST(pr.bsetupfee AS CHAR),
                                'tsetupfee', CAST(pr.tsetupfee AS CHAR),
                                'monthly', CAST(pr.monthly AS CHAR),
                                'quarterly', CAST(pr.quarterly AS CHAR),
                                'semiannually', CAST(pr.semiannually AS CHAR),
                                'annually', CAST(pr.annually AS CHAR),
                                'biennially', CAST(pr.biennially AS CHAR),
                                'triennially', CAST(pr.triennially AS CHAR)
                            )
                        ) AS pricing
                    FROM
                        tblpricing pr
                    JOIN
                        tblcurrencies curr ON pr.currency = curr.id
                    WHERE
                        pr.relid IN (SELECT id FROM tblproducts WHERE gid IN %s)
                        AND pr.type = 'product'
                    GROUP BY pr.relid
                ),
                sub_option_pricing AS (
                    SELECT
                        pr.relid AS sub_option_id,
                        JSON_ARRAYAGG(
                            JSON_OBJECT(
                                'currency_code', curr.code,
                                'prefix', curr.prefix,
                                'suffix', curr.suffix,
                                'msetupfee', CAST(pr.msetupfee AS CHAR),
                                'qsetupfee', CAST(pr.qsetupfee AS CHAR),
                                'ssetupfee', CAST(pr.ssetupfee AS CHAR),
                                'asetupfee', CAST(pr.asetupfee AS CHAR),
                                'bsetupfee', CAST(pr.bsetupfee AS CHAR),
                                'tsetupfee', CAST(pr.tsetupfee AS CHAR),
                                'monthly', CAST(pr.monthly AS CHAR),
                                'quarterly', CAST(pr.quarterly AS CHAR),
                                'semiannually', CAST(pr.semiannually AS CHAR),
                                'annually', CAST(pr.annually AS CHAR),
                                'biennially', CAST(pr.biennially AS CHAR),
                                'triennially', CAST(pr.triennially AS CHAR)
                            )
                        ) AS pricing
                    FROM
                        tblpricing pr
                    JOIN
                        tblcurrencies curr ON pr.currency = curr.id
                    WHERE
                        pr.type = 'configoptions'
                    GROUP BY pr.relid
                ),
                custom_fields AS (
                    SELECT
                        cf.*
                    FROM
                        tblcustomfields cf
                    WHERE
                        cf.relid IN (SELECT id FROM tblproducts WHERE gid IN %s)
                )
                SELECT
                    p.product_id,
                    COALESCE(p.translated_description, p.description) AS description,
                    p.gid,
                    p.module,
                    p.name,
                    p.paytype,
                    p.pid,
                    p.slug,
                    p.type,
                    p.country_code,
                    COALESCE(pp.pricing, '[]') AS product_pricing,
                    COALESCE(sp.pricing, '[]') AS sub_option_pricing,
                    p.option_id,
                    p.option_name,
                    p.sub_option_id,
                    p.sub_option_name,
                    cf.id AS customfield_id,
                    cf.type AS customfield_type,
                    cf.fieldname,
                    cf.description AS customfield_description,
                    cfv.value AS customfield_value,
                    cf.required,
                    cf.adminonly
                               
                FROM
                    product_info p
                LEFT JOIN
                    product_pricing pp ON p.product_id = pp.relid
                LEFT JOIN
                    sub_option_pricing sp ON p.sub_option_id = sp.sub_option_id
                LEFT JOIN
                    custom_fields cf ON p.product_id = cf.relid
                LEFT JOIN tblcustomfieldsvalues cfv ON cf.id = cfv.fieldid
                WHERE
                    p.gid IN %s;
                """,
                    [language, gid_list, gid_list, gid_list, gid_list],
                )

                rows = cursor.fetchall()

            # Extract column names from the cursor description
            columns = [col[0] for col in cursor.description]

            products = {}
            for row in rows:
                product_data = dict(zip(columns, row))
                product_id = product_data["product_id"]

                if product_id not in products:
                    products[product_id] = {
                        "description": product_data["description"],
                        "gid": product_data["gid"],
                        "module": product_data["module"],
                        "name": product_data["name"],
                        "paytype": product_data["paytype"],
                        "pid": product_data["pid"],
                        "slug": product_data["slug"],
                        "type": product_data["type"],
                        "country_code": product_data["country_code"],
                        "pricing": {},
                        "configoptions": {"configoption": []},
                        "customfields": {"customfield": []},
                    }

                # Add product pricing
                product_pricing_list = json.loads(product_data.pop("product_pricing"))
                for pricing in product_pricing_list:
                    currency_code = pricing.pop("currency_code")
                    products[product_id]["pricing"][currency_code] = pricing

                # Check if option_id is not None before processing
                option_id = product_data["option_id"]
                if option_id is not None:
                    option = next(
                        (
                            opt
                            for opt in products[product_id]["configoptions"][
                                "configoption"
                            ]
                            if opt["id"] == option_id
                        ),
                        None,
                    )
                    if not option:
                        option = {
                            "id": option_id,
                            "name": product_data["option_name"],
                            "rawName": product_data["option_name"],
                            "recurring": None,
                            "required": product_data["option_name"],
                            "options": {"option": []},
                        }
                        products[product_id]["configoptions"]["configoption"].append(
                            option
                        )

                    # Check if sub_option_id is not None before processing
                    sub_option_id = product_data["sub_option_id"]
                    if sub_option_id is not None:
                        sub_option = next(
                            (
                                sub_opt
                                for sub_opt in option["options"]["option"]
                                if sub_opt["id"] == sub_option_id
                            ),
                            None,
                        )
                        if not sub_option:
                            sub_option = {
                                "id": sub_option_id,
                                "name": product_data["sub_option_name"],
                                "rawName": product_data["sub_option_name"],
                                "recurring": None,
                                "required": product_data["sub_option_name"],
                                "pricing": {},
                            }
                            option["options"]["option"].append(sub_option)

                        # Add sub-option pricing
                        sub_option_pricing_list = json.loads(
                            product_data.pop("sub_option_pricing")
                        )
                        for pricing in sub_option_pricing_list:
                            currency_code = pricing.pop("currency_code")
                            sub_option["pricing"][currency_code] = pricing

                # Add custom fields without duplicates
                customfield_id = product_data.get("customfield_id")
                if customfield_id:
                    existing_customfield = next(
                        (
                            cf
                            for cf in products[product_id]["customfields"][
                                "customfield"
                            ]
                            if cf["id"] == customfield_id
                        ),
                        None,
                    )

                    if not existing_customfield and product_data["adminonly"] != "on":
                        customfield = {
                            "id": customfield_id,
                            "name": product_data["fieldname"],
                            "description": product_data["customfield_description"],
                            "value": product_data["customfield_value"],
                            "required": product_data["required"],
                        }
                        products[product_id]["customfields"]["customfield"].append(
                            customfield
                        )

            productList = list(products.values())

            res = {
                "result": "success",
                "totalresults": len(productList),
                "products": {"product": productList},
            }

            return Response(res, status=status.HTTP_200_OK)

        except Exception as e:

            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
