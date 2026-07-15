import requests
from . import virtualizor
from . import virtualizor_enduser
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from apps.whmcpanel.api import whmcs
from apps.whmcpanel.models import Tblhosting, Tblcustomfieldsvalues, Tblcustomfields
from apps.whmcsuser.models import Tblclients
from permissions.PermissionGuard import HasPermission
from rest_framework.decorators import api_view, permission_classes
import pandas as pd
from django.db import connection, DatabaseError
from . import utils


class VirtualizorAPIError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "An error occurred while communicating with the API."
    default_code = 'api_error'


class ListUserVpsAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    # user is the email of the client ta owns the VPS in virtualizor
    def get(self, request, user):

        vpsid = request.query_params.get('vpsid', None)

        client = Tblclients.objects.get(email=user)
        self.permission_classes = [
            IsAuthenticated, HasPermission('products', client.id)]
        self.check_permissions(request)

        try:
            response = virtualizor.list_user_vps(user, vpsid=vpsid)
            if (len(response) > 0):
                vpsids = [v['vpsid'] for v in response.values()]
                vpsids_joined = ','.join(vpsids)
                vps_status = virtualizor.get_vps_status(vpsids_joined)

                return Response({"vps-list": response, "status": vps_status['status']}, status=status.HTTP_200_OK)
            else:
                return Response({"vps-list": False, "status": False}, status=status.HTTP_200_OK)
        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class GetVPSDetailsAPIView(APIView):

    def get(self, request, vpsid):

        try:
            with connection.cursor() as cursor:

                cursor.execute("""
                    SELECT tblhosting.userid, cfv.relid as serviceId, tblhosting.amount, tblhosting.billingcycle, tblclients.id AS client_id
                    FROM tblcustomfieldsvalues cfv 
                    JOIN tblcustomfields cf ON cfv.fieldid = cf.id 
                    JOIN tblhosting ON cfv.relid = tblhosting.id
                    JOIN tblclients ON tblhosting.userid = tblclients.id
                    WHERE cfv.value = %s AND cf.fieldname = 'vpsid'
                """, [vpsid])

                data = cursor.fetchone()

                if data is None:
                    return Response({'error': 'VPS not found'}, status=status.HTTP_404_NOT_FOUND)

                vps_owner_id = data[0]
                serviceId = data[1]
                recurringamount = data[2]
                billingcycle = data[3]
                client_id = data[4]

                self.permission_classes = [
                    IsAuthenticated, HasPermission('products', vps_owner_id)]
                self.check_permissions(request)

            response = virtualizor.get_vps_details(vpsid)

            if (len(response) > 0):
                response[f"{vpsid}"]["serviceId"] = serviceId
                response[f"{vpsid}"]["recurringamount"] = recurringamount
                response[f"{vpsid}"]["billingcycle"] = billingcycle
                response[f"{vpsid}"]["client_id"] = client_id
                response[f"{vpsid}"]["disk_used"] = utils.deserialize_php_array(
                    response[f"{vpsid}"]["cached_disk"])

                vpsids = [v['vpsid'] for v in response.values()]
                vpsids_joined = ','.join(vpsids)
                vps_status = virtualizor.get_vps_status(vpsids_joined)

                return Response({"vps-list": response, "status": vps_status['status']}, status=status.HTTP_200_OK)
            else:
                return Response({"vps-list": False, "status": False}, status=status.HTTP_200_OK)

        except DatabaseError as e:
            return Response({'error': 'Error loading vps details, please try again'}, status=status.HTTP_400_BAD_REQUEST)


# https://www.virtualizor.com/docs/admin-api/api-vps-statistics/


class GetVpsStatsAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vpsid):

        # in format year-month example: 202309
        date = request.query_params.get('date', None)

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('products', product.userid)]
        self.check_permissions(request)

        try:

            response = virtualizor.get_vps_stats(vpsid, date)

            if (response['vps_stats'] and len(response['vps_stats']) > 0):

                # Convert to DataFrame
                df = pd.DataFrame(response['vps_stats'], columns=['vpsid', 'time', 'status', 'disk',
                                                                  'inode', 'ram', 'cpu', 'actual_cpu', 'net_in', 'net_out', 'io_read', 'io_write'])

                # Convert timestamp column to datetime format and extract the date
                df['time'] = df['time'].astype(float)
                df['Date'] = pd.to_datetime(df['time'], unit='s').dt.date

                # Group by Date
                grouped = df.groupby('Date').apply(lambda x: x.drop(
                    'Date', axis=1).to_dict(orient='records'))

                # Convert the grouped Series to the desired format
                result = [{str(date): records}
                          for date, records in grouped.items()]

                return Response({'vps_stats': result}, status=status.HTTP_200_OK)
            else:
                return Response(response, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class ControlVpsStatus(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):

        # in format year-month example: 202309
        # action can be start | stop | restart | poweroff
        action = request.data.get('action', None)
        vpsid = request.data.get('vpsid', None)

        if not action or not vpsid:
            return Response({'message': 'The following parameters are required: action, vpsid'}, status=status.HTTP_400_BAD_REQUEST)

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            response = virtualizor.control_vps(vpsid, action)

            return Response(response, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class VpsHostnamePassAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def put(self, request, vpsid):
        hostname = request.data.get('hostname', None)
        password = request.data.get('password', None)
        user = request.user

        if not hostname and not password:
            return Response({'message': 'Please proved one of the two parameters: hostname, password'}, status=status.HTTP_400_BAD_REQUEST)

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:

            if hostname is not None:
                response = virtualizor.update_vps_hostnamepass(
                    vpsid, 'hostname', hostname)

                # Update in whmcs tblhosting table
                product.domain = hostname
                product.updated_at = timezone.now()
                product.save(update_fields=['domain', 'updated_at'])

            if password is not None:
                response = virtualizor.update_vps_hostnamepass(
                    vpsid, 'rootpass', password)

            if ('error' in response):
                return Response(response['error'], status=status.HTTP_400_BAD_REQUEST)

            return Response(response['done'], status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class DeleteVpsApiView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def _get_client_id(self, request, from_data=False):
        source = request.data if from_data else request.query_params
        return source.get('clientid', None)

    def get(self, request, vpsid):

        clientid = self._get_client_id(request)
        if not clientid:
            return Response({'message': 'The following parameters are required: clientid'}, status=status.HTTP_400_BAD_REQUEST)

        product = virtualizor.get_product_by_vpsid(
            vpsid)  # The vps product register in whmcs

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            data = whmcs.get_vps_cancel_request(clientid, vpsid, product)

            if data:
                return Response(data, status=status.HTTP_200_OK)
            else:
                return Response({"message": "No cancellation request was found for this VPS"}, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))

    def post(self, request, vpsid):

        clientid = self._get_client_id(request, from_data=True)
        cancel_type = request.data.get('type', None)
        reason = request.data.get('reason', '')

        if not all([vpsid, clientid, cancel_type]):
            return Response({'message': 'The following parameters are required: vpsid, clientid, type'}, status=status.HTTP_400_BAD_REQUEST)

        product = virtualizor.get_product_by_vpsid(
            vpsid)  # The vps product register in whmcs

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            data = whmcs.delete_vps_product(
                vpsid, clientid, cancel_type, reason, product)

            if 'error' in data:
                return Response({'error': data['error']}, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response(data, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class VirtualizorOSTemplates(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        try:
            data = virtualizor.os_templates()
            return Response(data, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))

    def post(self, request):

        if request.data['sshkey']:
            ssh_key = request.data['sshkey']
        else:
            ssh_key = None

        required_fields = ["vpsid", "osid", "newpass", "conf"]

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data])
            return Response({'error': f'Missing required parameters: {missing_fields}'}, status=status.HTTP_400_BAD_REQUEST)

        vpsid, osid, newpass, conf = (
            request.data[field] for field in required_fields)

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            data = virtualizor.rebuild_vps(vpsid, osid, newpass, conf, ssh_key)
            if 'done' in data and data['done'] == 1:
                return Response({'success': 'Your VPS is being rebuilt'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Error rebuilding the VPS. Please try again.'})

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class VpsSSHkeys(APIView):

    def get(self, request, vpsid):

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            data = virtualizor_enduser.get_sshkeys(vpsid)

            return Response(data, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))

    def post(self, request, vpsid):

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        required_fields = ["sshkeyname", "sshkey", 'addAndApply']

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data])
            return Response({'error': f'Missing required parameters: {missing_fields}'}, status=status.HTTP_400_BAD_REQUEST)

        sshkeyname, sshkey, addAndApply = (
            request.data[field] for field in required_fields)

        try:
            data = virtualizor_enduser.create_sshkey(vpsid, sshkeyname, sshkey)
            if addAndApply:
                if data['keyid']:
                    apply_ssh_data = virtualizor_enduser.apply_sshkeys(
                        vpsid, data['keyid'])
                    return Response(apply_ssh_data, status=status.HTTP_200_OK)
                else:
                    return Response(data, status=status.HTTP_200_OK)
            else:
                return Response(data, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))

    def put(self, request, vpsid):

        sshkeyid = request.data.get('sshkeyid', None)

        if (sshkeyid):

            product = virtualizor.get_product_by_vpsid(vpsid)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', product.userid)]
            self.check_permissions(request)

            try:
                data = virtualizor_enduser.delete_sshkeys(vpsid, sshkeyid)

                return Response(data, status=status.HTTP_200_OK)

            except virtualizor.VirtualizorAPIException as e:
                raise VirtualizorAPIError(detail=str(e))

        return Response({'error': 'You need to provide a SSH key id .'})

    def patch(self, request, vpsid):

        sshkeyid = request.data.get('sshkeyid', None)

        if (sshkeyid):

            product = virtualizor.get_product_by_vpsid(vpsid)

            self.permission_classes = [
                IsAuthenticated, HasPermission('manageproducts', product.userid)]
            self.check_permissions(request)

            try:
                data = virtualizor_enduser.apply_sshkeys(
                    vpsid, sshkeyid)

                return Response(data, status=status.HTTP_200_OK)

            except virtualizor.VirtualizorAPIException as e:
                raise VirtualizorAPIError(detail=str(e))

        return Response({'error': 'You need to provide a SSH key id .'})


class VpsInstallCpanel(APIView):

    def get(self, request, vpsid):

        product = virtualizor.get_product_by_vpsid(vpsid)

        self.permission_classes = [
            IsAuthenticated, HasPermission('manageproducts', product.userid)]
        self.check_permissions(request)

        try:
            data = virtualizor_enduser.install_cpanel(vpsid)

            return Response(data, status=status.HTTP_200_OK)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


'''
Get the WHMCS service Id related to the VPS id in virtualizor
'''


class VpsWhmcsService(APIView):
    def get(self, request, vpsid):
        server = virtualizor.get_product_by_vpsid(
            vpsid)  # The vps product register in whmcs

        self.permission_classes = [
            IsAuthenticated, HasPermission('products', server.userid)]
        self.check_permissions(request)

        return Response({'vpsServiceId': server.id}, status=status.HTTP_200_OK)


class ListUserSshKey(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    # user is the email of the client ta owns the VPS in virtualizor
    def get(self, request, user):

        try:

            client = Tblclients.objects.get(email=user)
            self.permission_classes = [
                IsAuthenticated, HasPermission('products', client.id)]
            self.check_permissions(request)

            response = virtualizor.get_virtualizor_user_id(user)
            ssh_keys = {}
            if response and response.get("users"):
                for user_id, user_info in response["users"].items():
                    uid = user_info.get("uid")
                    if uid:
                        user_ssh_keys = virtualizor.list_ssh_keys_by_user(uid)
                        if 'error' in user_ssh_keys and len(user_ssh_keys['error']) > 0:
                            ssh_keys = {}
                        else:
                            ssh_keys = {**user_ssh_keys['ssh_keys']}

            if ssh_keys:
                return Response({"ssh_keys": ssh_keys}, status=status.HTTP_200_OK)
            else:
                return Response({"ssh": False}, status=status.HTTP_200_OK)

        except Tblclients.DoesNotExist:
            return Response({"error": "Client not found."}, status=status.HTTP_404_NOT_FOUND)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class ListVpsUserLogs(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vpsid):

        try:
            server = virtualizor.get_product_by_vpsid(
                vpsid)

            self.permission_classes = [
                IsAuthenticated, HasPermission('products', server.userid)]
            self.check_permissions(request)

            logs = virtualizor_enduser.get_vps_user_logs(vpsid)

            log_entries = logs.get('logs', {})
            transformed_logs = [[log_id, log_data]
                                for log_id, log_data in log_entries.items()]

            if transformed_logs:
                return Response({'logs': transformed_logs}, status=status.HTTP_200_OK)
            else:
                return Response({"List logs error": False}, status=status.HTTP_200_OK)

        except Tblclients.DoesNotExist:
            return Response({"error": "Error during list logs."}, status=status.HTTP_404_NOT_FOUND)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))


class ListVpsTaskLogs(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vpsid):

        try:
            server = virtualizor.get_product_by_vpsid(
                vpsid)

            self.permission_classes = [
                IsAuthenticated, HasPermission('products', server.userid)]
            self.check_permissions(request)

            tasks = virtualizor_enduser.get_vps_tasks_logs(vpsid)

            log_entries = tasks.get('tasks', {})
            transformed_tasks = [[log_id, log_data]
                                 for log_id, log_data in log_entries.items()]

            if transformed_tasks:
                return Response({'logs': transformed_tasks}, status=status.HTTP_200_OK)
            else:
                return Response({"List tags error": False}, status=status.HTTP_200_OK)

        except Tblclients.DoesNotExist:
            return Response({"error": "Error during list tasks."}, status=status.HTTP_404_NOT_FOUND)

        except virtualizor.VirtualizorAPIException as e:
            raise VirtualizorAPIError(detail=str(e))
