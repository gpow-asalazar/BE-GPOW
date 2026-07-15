import json
import environ
import requests
import datetime
from rest_framework import status
from rest_framework.response import Response
from greenpowbackend.settings.base import ENV
from apps.whmcpanel.models import Tblhosting, Tblcustomfieldsvalues, Tblcustomfields


env = environ.Env()
# reading .env file
environ.Env.read_env()

API_URL = env('VIRTUALIZOR_API_URL')
API_KEY = env('VIRTUALIZOR_API_KEY')
API_PASS = env('VIRTUALIZOR_API_PASSWORD')

CREDENTIALS = {
    'adminapikey': API_KEY,
    'adminapipass': API_PASS,
    "api": "json"
}

HEADERS = {
    'Content-Type': 'application/json'
}

'''Calls to virtualizor'''


def vzCall(act, get_params=None, post_params=None):
    """
    Make a call to Virtualizor API.

    Parameters:
    - act: Action to be taken by the Virtualizor API
    - get_params: GET parameters to be passed in the request
    - post_params: POST parameters to be passed in the request

    Returns:
    - JSON response from the Virtualizor API.
    """
    if get_params is None:
        get_params = {}

    if post_params is None:
        post_params = {}

    query_params = {
        'act': act,
        **get_params,
        **CREDENTIALS
    }

    try:

        if post_params:
            response = requests.post(
                API_URL, params=query_params, data=post_params)
        else:
            response = requests.get(
                API_URL, params=query_params, headers=HEADERS)

        response.raise_for_status()  # Raise an exception for HTTP errors
        data = response.json()

        return data

    except (requests.RequestException, ValueError) as e:
        # ValueError captures issues with `response.json()`
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class VirtualizorAPIException(Exception):
    """Custom exception for Virtualizor API related errors."""
    pass


def list_user_vps(user, vpsid=None):
    """
    List VPS for a specific user.

    Parameters:
    - user: Username for which VPS should be listed.

    Returns:
    - List of VPS associated with the user.
    """
    params = {"user": user}

    if vpsid is not None:
        params['vpsid'] = vpsid

    data = vzCall('vs', get_params=params)

    if 'vs' in data:
        return data['vs']
    else:
        raise VirtualizorAPIException("Unable to fetch VPS details.")


def get_vps_details(vpsid):
    """
        Get VPS details.

        Parameters:
        - vpsid: The id of the VPS in virtualizor.

        Returns:
        - The VPS data.
    """
    params = {"vpsid": vpsid}

    data = vzCall('vs', get_params=params)

    if 'vs' in data:
        return data['vs']
    else:
        raise VirtualizorAPIException("Unable to fetch VPS details.")


def get_vps_status(vps_ids=None):
    """
    List VPS status for the VPS ids provided.

    Parameters:
    - vps_ids: an array of VPS ids.

    Returns:
    - List of VPS status.
    """
    params = {"vs_status": vps_ids}

    data = vzCall('vs', get_params=params)

    return data


def get_vps_stats(vpsid, date=None):
    """
    Get VPS Stats.

    Parameters:
    - vpsid: The id of the VPS to look for.

    Returns:
    - VPS Statistics.
    """
    params = {"vpsid": vpsid, "svs": vpsid}

    if date is not None:
        params['show'] = date

    data = vzCall('vps_stats', get_params=params)

    return data


def control_vps(vpsid, action):
    """
    Make different actions on the vp, Parameter action can be: start, stop, restart, poweroff.

    Parameters:
    - vpsid: The id of the VPS to look for.

    Returns:
    - Done message if signal was sent correctly.
    """
    params = {"vpsid": vpsid, "action": action}

    data = vzCall('vs', get_params=params)

    return data


def update_vps_hostnamepass(vpsid, key, value):
    """
    Update the hostname or the value of the VPS depending on the type passed.

    Parameters:
    - type: The type up update to be done: hostname | rootpass

    Returns:
    - Done message and array of errors if exits.
    """

    params = {f"{key}": value, 'editvps': 1}

    data = vzCall('managevps', post_params={
        **params, "theme_edit": 1, "editvps": 1}, get_params={"vpsid": int(vpsid)})

    return data


def os_templates():
    """
        Get the OS templates available for showing to clients
    """

    data = vzCall('ostemplates')
    ostemplates = {}

    for osid, details in data['ostemplates'].items():
        if details['type'] == 'kvm':  # filter only the ones with type "kvm"
            distro = details['distro']
            if distro not in ostemplates:
                ostemplates[distro] = []
            ostemplates[distro].append({"id": osid, "name": details["name"]})

    return ostemplates


def rebuild_vps(vpsid, osid, newpass, conf, sshkey=None):
    """
    Rebuild VPS to install another OS distro

    Parameters:
    - vpsid: The id of the VPS to look for.
    - osid: The id oF the new operative system to install
    - newpass: password for the vps
    - conf: confirmation password for the vps. Should match with newpass

    Returns:
    - Done message if signal was sent correctly.
    """
    params = {"vpsid": vpsid, "osid": osid,
              "newpass": newpass, "conf": conf, "reos": 1}

    if sshkey is not None:
        params['sshkey'] = sshkey

    data = vzCall('rebuild', post_params=params)

    return data


def get_server_info(serverIp):
    """
    Get server information

    Parameters:
    - server ip: The ip address of the server

    Returns:
    - Information about the server
    """
    params = {"serverip	": serverIp}

    data = vzCall('servers', get_params=params)

    return data


def get_hardware_info(serverId):
    """
    Get server hardware information

    Parameters:
    - serverId: The id of the server in virtualizor

    Returns:
    - Information about the server hardware and more
    """
    params = {"changeserid": serverId}

    data = vzCall('manageserver', get_params=params)

    return data


def get_product_by_vpsid(vpsid):
    """
    Get the whmcs product related with the vpsid of virtualizor

    Parameter:
    - vpsid: The id of the vps in virtualizor

    return:
    - The TblHosting object that matches de criteria
    """

    customFieldValues = Tblcustomfieldsvalues.objects.filter(value=vpsid)

    if (customFieldValues.count() == 1):
        product = Tblhosting.objects.get(id=customFieldValues[0].relid)
    else:
        # if there is more than one custom field value equal to vpsid, we need to check which refers to the vps
        field_ids = customFieldValues.values_list('fieldid', flat=True)
        customField = Tblcustomfields.objects.get(
            id__in=field_ids, fieldname='vpsid')

        matching_field = [
            obj for obj in customFieldValues if obj.fieldid == customField.id]
        field = matching_field[0] if matching_field else None

        product = Tblhosting.objects.get(id=field.relid)

    return product


def get_virtualizor_user_id(email):
    """
    Get Virtualizor uid for a specific user.

    Parameters:
    - email: Email for Virtualizor account should be listed.

    Returns:
    - User information for virtualizor account.
    """
    params = {"email": email}

    data = vzCall('users', get_params=params)

    if data:
        return data
    else:
        raise VirtualizorAPIException("Unable to fetch VPS details.")


def list_ssh_keys_by_user(user_id):
    """
    Get Virtualizor uid for a specific user.

    Parameters:
    - user_id: user_id for Virtualizor account should be listed.

    Returns:
    - List of ssh keys for account.
    """
    params = {
        "uid": user_id,
        "list_ssh_keys": 1
    }

    data = vzCall('users', get_params=params)

    if data:
        return data
    else:
        raise VirtualizorAPIException("Unable to fetch VPS details.")
