import json
import time
import environ
import requests
import xmltodict
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

env = environ.Env()
# reading .env file
environ.Env.read_env()

enom_user = env('ENOM_USER')
enom_apikey = env('ENOM_API_KEY')
enom_url = env('ENOM_BASE_URL')

enom_credentials = {
    'uid': enom_user,
    'pw': enom_apikey,
    'responsetype': 'xml'
}


def build_whois_xml_data(values):
    # Build XML to update whois information in namecheap
    xml = f"""
    <contactdetails>
    <Registrant>
        <First_Name>{values['first_Name']}</First_Name>
        <Last_Name>{values['last_Name']}</Last_Name>
        <Organisation_Name>{values['organisation_Name']}</Organisation_Name>
        <Address_1>{values['address1']}</Address_1>
        <Address_2>{values['address2']}</Address_2>
        <City>{values['city']}</City>
        <State>{values['state']}</State>
        <Postcode>{values['postcode']}</Postcode>
        <Country>{values['country']}</Country>
        <Phone>{values['phone']}</Phone>
        <Email>{values['email']}</Email>
    </Registrant>
    <Tech>
        <First_Name>{values['first_Name']}</First_Name>
        <Last_Name>{values['last_Name']}</Last_Name>
        <Organisation_Name>{values['organisation_Name']}</Organisation_Name>
        <Address_1>{values['address1']}</Address_1>
        <Address_2>{values['address2']}</Address_2>
        <City>{values['city']}</City>
        <State>{values['state']}</State>
        <Postcode>{values['postcode']}</Postcode>
        <Country>{values['country']}</Country>
        <Phone>{values['phone']}</Phone>
        <Email>{values['email']}</Email>
    </Tech>
    <Admin>
        <First_Name>{values['first_Name']}</First_Name>
        <Last_Name>{values['last_Name']}</Last_Name>
        <Organisation_Name>{values['organisation_Name']}</Organisation_Name>
        <Address_1>{values['address1']}</Address_1>
        <Address_2>{values['address2']}</Address_2>
        <City>{values['city']}</City>
        <State>{values['state']}</State>
        <Postcode>{values['postcode']}</Postcode>
        <Country>{values['country']}</Country>
        <Phone>{values['phone']}</Phone>
        <Email>{values['email']}</Email>
    </Admin>
    </contactdetails>
    """

    return xml


# def update_whois_info(xml, domainid):


#     credentials = {
#         'identifier': whmcs_identifier,
#         'secret': whmcs_secret,
#         "responsetype": "json",
#     }

#     headers = {
#         'Content-Type': 'application/x-www-form-urlencoded'
#     }

#     try:
#         params = {
#             'action': 'DomainUpdateWhoisInfo',
#             'xml': xml,
#             'domainid': domainid,
#             **credentials
#         }

#         # search the availability of the spotlight domains
#         response = requests.post(whmcs_url, params=params, headers=headers)
#         data = response.json()

#         return data

#     except requests.exceptions.RequestException as e:
#         return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_cert_id(enomOrderid, orderCreatedAt):

    max_retries = 3
    retry_delay = 5

    CERT_STATUS = 1  # This is the status for the cert. 1 = Awaiting Configuration

    try:
        params = {
            'command': 'CertGetCerts',
            'CertStatusID': CERT_STATUS,
            'OrderDateStart': orderCreatedAt,
            **enom_credentials
        }

        retry_count = 0
        certs_data = None

        '''We should wait and try again to get the certificate data from Enom because the APi of Enom is updating the last SSL bought'''
        while retry_count < max_retries:
            response = requests.get(enom_url, params=params)
            certs_data = xmltodict.parse(response.content)[
                'interface-response']

            if 'CertGetCerts' in certs_data and certs_data['CertGetCerts'] is not None:
                break

            retry_count += 1
            time.sleep(retry_delay)

        if certs_data is not None:
            total_certs = certs_data['CertGetCerts']['Certs']['Count']

            # If total certs returned is equal to 1
            if (int(total_certs) == 1):
                currentCert = certs_data['CertGetCerts']['Certs']['Cert']
                if (currentCert['OrderID'] == enomOrderid):
                    return currentCert

            # If total certs returned are > 1
            elif (int(total_certs) > 1):
                for currentCert in certs_data['CertGetCerts']['Certs']['Cert']:
                    if (currentCert['OrderID'] == enomOrderid):
                        return currentCert
            else:
                return {}

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_cert_type(prodType):

    print(prodType)

    SSL_ESSENTIAL = '211'
    SSL_SECTIGO_UCC_DV = '270'
    SSL_ESSENTIAL_WILDCARD = '214'

    '''
        Symantec
        GeoTrust
        RapidSSL
        VeriSign
    '''

    others = {
        1: 'Apache + MOD SSL',
        2: 'Apache + Raven',
        3: 'Apache + SSLeay',
        4: 'C2Net Stronghold',
        7: 'IBM HTTP',
        8: 'iPlanet Server 4.1',
        9: 'Lotus Domino Go 4.6.2.51',
        10: 'Lotus Domino Go 4.6.2.6+',
        11: 'Lotus Domino 4.6+',
        12: 'Microsoft IIS 4.0',
        13: 'Microsoft IIS 5.0',
        14: 'Netscape Enterprise/FastTrack',
        17: 'Zeus v3+',
        18: 'Other',
        20: 'Apache + OpenSSL',
        21: 'Apache 2',
        22: 'Apache + ApacheSSL',
        23: 'Cobalt Series',
        24: 'Cpanel',
        25: 'Ensim',
        26: 'Hsphere',
        27: 'Ipswitch',
        28: 'Plesk',
        29: 'Jakarta-Tomcat',
        30: 'WebLogic (all versions)',
        31: "O'Reilly WebSite Professional",
        32: 'WebStar',
        33: 'Microsoft IIS 6.0'
    }

    comodo = {
        1001: 'AOL',
        1002: 'Apache/ModSSL',
        1003: 'Apache-SSL (Ben-SSL, not Strong-hold)',
        1004: 'C2Net Strongholdold',
        1005: 'Cobalt Raq',
        1006: 'Covalent Server Software',
        1007: 'IBM HTTP Server',
        1008: 'IBM Internet Connection Server',
        1009: 'iPlanet',
        1010: 'Java Web Server (Javasoft / Sun)',
        1011: 'Lotus Domino',
        1012: 'Lotus Domino Go!',
        1013: 'Microsoft IIS 1.x to 4.x',
        1014: 'Microsoft IIS 5.x and later',
        1015: 'Netscape Enterprise Server',
        1016: 'Netscape FastTrack',
        1017: 'Novell Web Server',
        1018: 'Oracle',
        1019: 'Quid Pro Quo',
        1020: 'R3 SSL Server',
        1021: 'Raven SSL',
        1022: 'RedHat Linux',
        1023: 'SAP Web Application Server',
        1024: 'Tomcat',
        1025: 'Website Professional',
        1026: 'WebStar 4.x and later',
        1027: 'Web Ten (from Tenon)',
        1028: 'Zeus Web Server',
        1029: 'Ensim',
        1030: 'Plesk',
        1031: 'WHM/cPanel',
        1032: 'H-Sphere',
        1000: 'Otherold',
    }

    if prodType in [SSL_ESSENTIAL, SSL_SECTIGO_UCC_DV, SSL_ESSENTIAL_WILDCARD]:
        return comodo


def configure_ssl_cert(input):

    try:
        params = {
            'command': 'CertConfigureCert',
            **input,
            **enom_credentials
        }

        response = requests.get(enom_url, params=params)
        cert_data = xmltodict.parse(response.content)['interface-response']

        return cert_data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def send_approver_email(input):

    try:
        params = {
            'command': 'CertPurchaseCert',
            **input,
            **enom_credentials
        }

        response = requests.get(enom_url, params=params)
        data = xmltodict.parse(response.content)['interface-response']

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_contact_data(input):

    try:
        params = {
            'command': 'GetContacts',
            **input,
            **enom_credentials
        }

        response = requests.get(enom_url, params=params)
        data = xmltodict.parse(response.content)['interface-response']

        return data

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
