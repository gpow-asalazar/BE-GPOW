import json
import environ
import requests
import datetime
import xmltodict
import pandas as pd
from rest_framework import status
from greenpowbackend.settings.base import ENV
from rest_framework.response import Response
from django.forms.models import model_to_dict
from apps.whmcpanel.models import (
    Tblhosting,
    Tblproducts,
    Tblservers,
    Tblcreditcards,
    Tblcancelrequests,
    Tblpricing,
    Tbldomainpricing,
)
from apps.whmcsuser.models import (
    Tblaffiliates,
    TblaffiliatesReferrers,
    Tblaffiliateshistory,
    Tblaffiliateswithdrawals,
    Tblaffiliatespending,
    Tblaffiliatesaccounts,
)

env = environ.Env()
# reading .env file
environ.Env.read_env()

activeEnv = env("ACTIVE_ENV")
whmcs_base_url = ENV[activeEnv]["BASE_URL"]
whmcs_url = ENV[activeEnv]["BASE_URL"] + "/includes/api.php"
whmcs_identifier = env("WHMCS_IDENTIFIER")
whmcs_secret = env("WHMCS_SECRET")
adminUser = env("WHMCS_ADMIN_USER")

credentials = {
    "identifier": whmcs_identifier,
    "secret": whmcs_secret,
    "responsetype": "json",
}

headers = {"Content-Type": "application/x-www-form-urlencoded"}

# Append access key to whmcs api calls only if the environment is dev
if activeEnv == "dev":
    whmcs_access_key = env("WHMCS_ACCESS_KEY")
    credentials["accesskey"] = whmcs_access_key


def getTLDPricing():
    try:
        params = {"action": "GetTLDPricing", **credentials}

        # search the availability of the spotlight domains
        response = requests.post(whmcs_url, params=params, headers=headers)
        data = json.loads(response.content.decode())

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getTLDYearlyRegisterPricing():
    try:
        tld_pricing = {}
        # Get the TLD pricing set in whmcs and extract them in a dictionary
        tld_prices = getTLDPricing()

        if tld_prices["result"] == "success":

            # loop through each TLD in the pricing dictionary
            for tld, pricing_info in tld_prices["pricing"].items():
                # extract the pricing information for option 1 from the "register" price
                if "register" in pricing_info.keys():
                    option_1_price = pricing_info["register"]["1"]
                    # store the TLD and pricing information in the new dictionary
                    tld_pricing[tld] = option_1_price

        return tld_pricing

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def addInvoicePayment(invoiceid, transid, gateway, date, amount, fees):

    try:
        params = {
            "action": "AddInvoicePayment",
            "invoiceid": invoiceid,
            "transid": transid,
            "gateway": gateway,
            "date": date,
            "noemail": True,
            "amount": amount,
            "fees": fees,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def stripe_fee_usd(stripe_transaction):
    return round(
        stripe_transaction["fee"] / 100 / stripe_transaction["exchange_rate"], 2
    )


def addStripeTransactionToWhmcs(
    stripe_transaction, original_amount, clientid, invoiceid
):
    date = datetime.datetime.fromtimestamp(stripe_transaction["created"])
    transac_date = (date.strftime("%d/%m/%Y %H:%M"),)
    transac_fee = stripe_fee_usd(stripe_transaction)

    # stripe_transaction = stripe.PaymentIntent.retrieve('pi_3NBNflFYmERFGSJj03Czpwln')

    transaction = {
        "action": "AddTransaction",
        "paymentmethod": "stripe",
        "userid": clientid,
        "invoiceid": invoiceid,
        "transid": stripe_transaction["id"],
        "date": transac_date[0],
        "currencyid": stripe_transaction["currency"],
        "description": stripe_transaction["description"],
        "amountin": original_amount,
        # Calculate the transactions fees in dollars (EUR fee / exchange rate)
        "fees": transac_fee,
        "rate": stripe_transaction["exchange_rate"],
        **credentials,
    }

    try:
        response = requests.post(whmcs_url, params=transaction, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getInvoice(invoiceid):

    try:

        params = {"action": "GetInvoice", "invoiceid": invoiceid, **credentials}

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Prepare the params to create the stripe payment inten base on the case (new cards, stores payment methods, etc..)


def prepareStripePaymentIntent(
    invoiceid, confirm=False, customer=None, paymentMethod=None, futureUsage=False
):
    data = getInvoice(invoiceid)
    if data["result"] == "success":
        total = float(data["total"])

        # convert the amount to pay in cents since stripe requires it
        amount_in_cents = int(total * 100)

        intent = {
            "amount": amount_in_cents,
            "description": f"CLOUD SERVICES {invoiceid}",
            "statement_descriptor_suffix": f"CLOUD SERVICES {invoiceid}",
            "currency": "usd",
        }

        if confirm:
            intent["confirm"] = True

        if customer:
            intent["customer"] = customer

        if paymentMethod:
            intent["payment_method"] = paymentMethod

        if futureUsage:
            intent["setup_future_usage"] = "off_session"

        return intent


def acceptOrder(orderId):

    try:
        params = {
            "action": "AcceptOrder",
            "orderid": orderId,
            "autosetup": True,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        return response

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Insert new tlds from Enom if exists in tbldomainpricing


def insertNewTldsInTblDomainPricing(enom_pricing_df):

    tld_queryset = Tbldomainpricing.objects.all().values("id", "extension")
    tld_df = pd.DataFrame.from_records(tld_queryset)

    # Find the records in enom_pricing_df that are not in pricing_df based on extension
    missing_records_df = enom_pricing_df[
        ~enom_pricing_df["extension"].isin(tld_df["extension"])
    ]

    # If there are new tlds in enom, add them to the tbldomainpricing table
    if len(missing_records_df) > 0:
        newtlds_df = pd.DataFrame(
            {
                "extension": missing_records_df["extension"],
                "dnsmanagement": 0,
                "emailforwarding": 0,
                "idprotection": 0,
                "eppcode": 0,
                "order": 0,
                "grace_period": -1,
                "grace_period_fee": 0,
                "redemption_grace_period": -1,
                "redemption_grace_period_fee": -1,
                "created_at": datetime.datetime.now(),
                "updated_at": datetime.datetime.now(),
                "autoreg": "enom",
            }
        )

        data = newtlds_df.to_dict(orient="records")
        newTlds = Tbldomainpricing.objects.bulk_create(
            [Tbldomainpricing(**row) for row in data]
        )
        return len(newTlds)
    else:
        return 0


# Insert new register, renew and transfer for new tlds in tbldomainpricing


def createDomainPriceInTblDomainpricing(enom_pricing_df):
    pricing_queryset = Tblpricing.objects.filter(type="domainregister").values(
        "id", "type", "currency", "relid", "msetupfee"
    )
    pricing_df = pd.DataFrame.from_records(pricing_queryset)

    # Get tlds from tbldomainpricing again to retrive the most updated tlds after insertion (if there where new tlds from enom)
    tld_queryset = Tbldomainpricing.objects.all().values("id", "extension")
    tld_df = pd.DataFrame.from_records(tld_queryset)

    # Merge the two DataFrames based on matching relid and id fields
    merged_df = pd.merge(
        pricing_df,
        tld_df[["id", "extension"]],
        left_on="relid",
        right_on="id",
        how="left",
    )

    tld_df = pd.merge(
        enom_pricing_df,
        tld_df[["id", "extension"]],
        left_on="extension",
        right_on="extension",
        how="left",
    )

    # Assign the merged DataFrame back to the pricing_df
    pricing_df = merged_df
    pricing_df.rename(columns={"id_x": "pricing_id"}, inplace=True)
    pricing_df.rename(columns={"id_y": "domainpricing_id"}, inplace=True)

    missing_in_tblpricing_df = tld_df[
        ~tld_df["extension"].isin(pricing_df["extension"])
    ]

    if len(missing_in_tblpricing_df) > 0:

        baseDict = {
            "currency": "1",
            "relid": missing_in_tblpricing_df["id"],
            "qsetupfee": 0,
            "ssetupfee": 0,
            "asetupfee": 0,
            "bsetupfee": 0,
            "tsetupfee": 0,
            "monthly": 0,
            "quarterly": 0,
            "semiannually": 0,
            "annually": 0,
            "biennially": 0,
            "triennially": 0,
        }

        # Get register, renew, and transfer price from new TLDs to intert in tbl pricing

        newregisterpricing_df = pd.DataFrame(
            {
                **baseDict,
                "type": "domainregister",
                "msetupfee": missing_in_tblpricing_df["registerprice"],
            }
        )

        newrenewpricing_df = pd.DataFrame(
            {
                **baseDict,
                "type": "domainrenew",
                "msetupfee": missing_in_tblpricing_df["renewprice"],
            }
        )

        newtransferpricing_df = pd.DataFrame(
            {
                **baseDict,
                "type": "domaintransfer",
                "msetupfee": missing_in_tblpricing_df["transferprice"],
            }
        )

        register_data = newregisterpricing_df.to_dict(orient="records")
        Tblpricing.objects.bulk_create([Tblpricing(**row) for row in register_data])

        renew_data = newrenewpricing_df.to_dict(orient="records")
        Tblpricing.objects.bulk_create([Tblpricing(**row) for row in renew_data])

        transfer_data = newtransferpricing_df.to_dict(orient="records")
        Tblpricing.objects.bulk_create([Tblpricing(**row) for row in transfer_data])

        return len(missing_in_tblpricing_df)

    else:
        return 0


def updatedDomainPricingInTblDomainPricing(enom_pricing_df):
    pricing_options = [
        {"whmcs": "domainregister", "enom": "registerprice"},
        {"whmcs": "domainrenew", "enom": "renewprice"},
        {"whmcs": "domaintransfer", "enom": "transferprice"},
    ]

    """Domain pricing has three types of pricing: register, renew, and transfer pricing. We need to
       Loop over those types and check if the pricing has changed in WHMCS vs Enom  
    """
    tldsUpdated = 0

    for pricingType in pricing_options:

        pricing_queryset = Tblpricing.objects.filter(
            type=pricingType["whmcs"]
        ).values(  # change
            "id", "type", "currency", "relid", "msetupfee"
        )
        pricing_df = pd.DataFrame.from_records(pricing_queryset)

        tld_queryset = Tbldomainpricing.objects.all().values("id", "extension")
        tld_df = pd.DataFrame.from_records(tld_queryset)

        # Merge the DataFrames based on the 'extension' and 'tld' columns
        merged_df = pd.merge(
            pricing_df,
            tld_df[["id", "extension"]],
            left_on="relid",
            right_on="id",
            how="left",
        )

        pricing_df = merged_df
        pricing_df.rename(columns={"id_x": "pricing_id"}, inplace=True)

        # Merge the dataframes on 'extension' column
        merged_df = pricing_df.merge(
            enom_pricing_df, on="extension", suffixes=("_pricing", "_enom")
        )

        merged_df["msetupfee"] = pd.to_numeric(merged_df["msetupfee"], errors="coerce")

        # Filter the records where pricing values differ
        different_prices_df = merged_df[
            merged_df["msetupfee"] != merged_df[pricingType["enom"]]
        ]  # change

        if len(different_prices_df) > 0:
            updateDict = {
                "id": different_prices_df["pricing_id"],
            }

            # Get register, renew, and transfer price from new TLDs to update in tbl pricing
            updatePricing_df = pd.DataFrame(
                {
                    **updateDict,
                    "type": pricingType["whmcs"],
                    "msetupfee": different_prices_df[pricingType["enom"]],
                }
            )

            data = updatePricing_df.to_dict(orient="records")
            Tblpricing.objects.bulk_update(
                [Tblpricing(**row) for row in data], fields=["msetupfee"]
            )

            tldsUpdated += len(different_prices_df)

    return tldsUpdated


def getClientPayMethod(clientId):
    try:

        params = {"action": "GetPayMethods", "clientid": clientId, **credentials}
        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def updatePayMethod(clientId, paymethodid, card_expiry):

    try:

        params = {
            "action": "UpdatePayMethod",
            "clientid": clientId,
            "paymethodid": paymethodid,
            "card_expiry": card_expiry,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def deletePayMethod(clientId, paymethodid):

    try:
        params = {
            "action": "DeletePayMethod",
            "clientid": clientId,
            "paymethodid": paymethodid,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getPaymethodById(clientId, paymethodid):
    try:
        params = {
            "action": "GetPayMethods",
            "clientid": clientId,
            "paymethodid": paymethodid,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Do the request as if you where using the WHMCS API documentation


def customRequest(params):

    try:
        request_params = {**params, **credentials}

        response = requests.post(whmcs_url, data=request_params, headers=headers)

        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        print(f"Error occurred: {e}")
        return {"error": "server error"}


def getInvoicePdf(invoiceId):
    try:
        params = {
            "invoiceId": invoiceId,
            "user": adminUser,  # it should be admin to get the invoice
        }

        response = requests.post(f"{whmcs_base_url}/getInvoicePdf.php", json=params)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getClient(email):

    try:

        params = {"action": "GetClientsDetails", "email": email, **credentials}

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def createClient(params):

    try:

        params = {"action": "AddClient", **params, **credentials}

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def find_product_with_vpsid(clientid, vpsid):
    params = {"action": "GetClientsProducts", "clientid": clientid, **credentials}

    products_response = requests.post(whmcs_url, params=params, headers=headers)
    products_data = products_response.json()
    products = products_data["products"]["product"]

    if "products" in products_data and "product" in products_data["products"]:
        for product in products:
            # Check if product has 'customfields' and if there are custom fields inside it
            customfields = product.get("customfields", {}).get("customfield", [])
            for field in customfields:
                # Check if the customfield has name 'vpsid' and the desired value
                if field.get("name") == "vpsid" and field.get("value") == str(vpsid):
                    return product
    return None


def delete_vps_product(vpsid, clientid, type, reason=None, product=None):
    """
    Delete VPS for a specific user.

    Parameters:
    - vpsid: The id of the VPS to delete.
    - clientid: the client id that owns the VPS
    - type: type of cancellation request, can be 'Immediate' or 'End of Billing Period'
    - reason: The reason the client provides for deleting the vps
    - Product: Thw whmcs tblhosting register related to this vps

    Returns:
    - Success or error message.
    """

    try:
        if product is None:
            vps_product = find_product_with_vpsid(clientid, vpsid)
        else:
            vps_product = {"id": product.id}

        cancel_params = {
            "action": "AddCancelRequest",
            "type": type,
            "serviceid": vps_product["id"],
            **credentials,
        }

        if reason is not None:
            cancel_params["reason"] = reason

        cancel_request = requests.post(whmcs_url, params=cancel_params, headers=headers)

        response = cancel_request.json()

        if response and response["result"] == "success":
            return response
        else:
            return {"error": response["message"]}

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_vps_cancel_request(clientid, vpsid, product=None):

    try:
        if product is None:
            vps_product = find_product_with_vpsid(clientid, vpsid)
        else:
            vps_product = {"id": product.id}

        if vps_product is not None:
            try:
                cancel_data = Tblcancelrequests.objects.get(relid=vps_product["id"])
                cancel_data = model_to_dict(cancel_data)

                return cancel_data
            except Tblcancelrequests.DoesNotExist:
                return None
        return None

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def create_invitation(clientId, email, permissions):
    try:
        params = {
            "action": "CreateClientInvite",
            "client_id": clientId,
            "email": email,
            "permissions": permissions,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def subscribe_marketing_email(clientid, subscribe):
    """
    Subscribe or unsubscribe client from marketing emails.

    Parameters:
    - clientid
    - subscribe: 0 is unsubscribe 1 is subscribe

    Returns:
    - Success or error message
    """

    try:

        params = {
            "action": "UpdateClient",
            "clientid": clientid,
            "marketingoptin": subscribe,
            **credentials,
        }

        response = requests.get(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def update_whois_info(xml, domainid):

    try:
        params = {
            "action": "DomainUpdateWhoisInfo",
            "xml": xml,
            "domainid": domainid,
            **credentials,
        }

        # search the availability of the spotlight domains
        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_client_products(clientid):

    try:
        params = {"action": "GetClientsProducts", "clientid": clientid, **credentials}

        products_response = requests.post(whmcs_url, params=params, headers=headers)
        products_data = products_response.json()

        if "products" in products_data and "product" in products_data["products"]:
            products = products_data["products"]["product"]
            return products
        else:
            return products_data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_affiliate_data(clientid):
    try:
        affiliate = Tblaffiliates.objects.filter(clientid=clientid).first()

        if affiliate:
            affiliate_data = {
                "date": affiliate.date,
                "visitors": affiliate.visitors,
                "paytype": affiliate.paytype,
                "payamount": affiliate.payamount,
                "onetime": affiliate.onetime,
                "balance": affiliate.balance,
                "withdrawn": affiliate.withdrawn,
                "affiliateId": affiliate.id,
                "referralsOrigin": get_referrals_origin(affiliate.id),
                "transactionsHistory": get_affiliate_transactions_history(affiliate.id),
                "withdrawHistory": get_affiliate_withdraw_history(affiliate.id),
                "pendingCommission": get_affiliate_pending_commission(affiliate.id),
            }
        else:
            affiliate_data = {"error": "Affiliate not found"}

        return affiliate_data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_referrals_origin(affiliateId):

    try:
        referrals = (
            TblaffiliatesReferrers.objects.filter(affiliate_id=affiliateId)
            .values("referrer")
            .distinct()
        )

        return referrals

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_affiliate_transactions_history(affiliateId):

    try:
        history = Tblaffiliateshistory.objects.filter(affiliateid=affiliateId).values()

        return history

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_affiliate_withdraw_history(affiliateId):

    try:
        history = Tblaffiliateswithdrawals.objects.filter(
            affiliateid=affiliateId
        ).values()

        return history

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_affiliate_pending_commission(affiliateId):
    try:
        affiliate_accounts = Tblaffiliatesaccounts.objects.filter(
            affiliateid=affiliateId
        ).values()
        affiliate_data = {}

        for key in affiliate_accounts:
            pending_commission = Tblaffiliatespending.objects.filter(
                id=key["id"]
            ).first()

            if pending_commission:
                pending_commission_dict = {
                    "id": pending_commission.id,
                    "affaccid": pending_commission.affaccid,
                    "amount": pending_commission.amount,
                    "clearingdate": pending_commission.clearingdate,
                    "created_at": pending_commission.created_at,
                    "updated_at": pending_commission.updated_at,
                }
                affiliate_data[key["id"]] = pending_commission_dict

        return affiliate_data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def upgrade_client_product(params):
    try:
        params = {
            "action": "UpgradeProduct",
            "type": "product",
            **params,
            **credentials,
        }

        products_response = requests.post(whmcs_url, params=params, headers=headers)
        products_data = products_response.json()

        return products_data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def cancel_order(oirderid):
    try:
        params = {"action": "CancelOrder", "orderid": oirderid, **credentials}

        cancel_response = requests.post(whmcs_url, params=params, headers=headers)
        order_cancelled = cancel_response.json()

        return order_cancelled

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getClientDetails(email):
    try:

        params = {"action": "GetClientsDetails", "email": email, **credentials}
        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getClientOrders(userId=None, status="pending", orderId=None):
    try:

        params = {"action": "GetOrders", **credentials}

        # If orderId is passed. Search the order by Id no matter the status, else search by status
        if orderId is None:
            params["userid"] = userId
            params["status"] = status
        else:
            params["id"] = orderId

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getClientInvoices(userId):
    try:

        params = {
            "action": "GetInvoices",
            "orderby": "status",
            "order": "desc",
            "limitnum": 10000,
            "userid": userId,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def getClientSingleInvoice(invoiceId):
    try:

        params = {"action": "GetInvoice", "invoiceid": invoiceId, **credentials}

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def addOrder(data):

    try:
        params = {
            "action": "AddOrder",
            **data,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def createInvoice(data):
    try:
        params = {
            "action": "CreateInvoice",
            **data,
            **credentials,
        }

        response = requests.post(whmcs_url, params=params, headers=headers)
        data = response.json()

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
