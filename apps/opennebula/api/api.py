from . import opennebula
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from permissions.PermissionGuard import HasPermission


class VMDetailsAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vm_id):
        try:
            client_id = request.user.client_id
            self.permission_classes = [
                IsAuthenticated,
                HasPermission("manageproduct", client_id),
            ]
            self.check_permissions(request)
            data = opennebula.get_vps_details(97)

            return Response(data, status=status.HTTP_200_OK)

        except:

            return Response(
                "Error getting vps details, please try again.",
                status=status.HTTP_400_BAD_REQUEST,
            )


class VMsshKeyAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def post(self, request, vm_id):

        try:
            client_id = request.user.client_id
            self.permission_classes = [
                IsAuthenticated,
                HasPermission("manageproduct", client_id),
            ]
            self.check_permissions(request)

            ssh_key = request.data["ssh_key"]
            data = opennebula.add_ssh_key(vm_id, ssh_key)

            return Response(data, status=status.HTTP_200_OK)

        except Exception as e:
            import logging

            logging.warning(f"Error in add_ssh_key: {e}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class VMLastMonitoringRecordAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vm_id):
        try:
            client_id = request.user.client_id
            self.permission_classes = [
                IsAuthenticated,
                HasPermission("manageproduct", client_id),
            ]
            self.check_permissions(request)
            data = opennebula.get_vps_last_monitoring_record(vm_id)

            return Response(data, status=status.HTTP_200_OK)

        except Exception as e:

            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class VMmonitoringAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def get(self, request, vm_id):

        try:
            client_id = request.user.client_id

            self.permission_classes = [
                IsAuthenticated,
                HasPermission("manageproduct", client_id),
            ]
            self.check_permissions(request)

            date = request.query_params.get("date", None)
            data = opennebula.get_vps_monitoring(vm_id, date)

            return Response(data, status=status.HTTP_200_OK)

        except Exception as e:

            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class VMhostnameAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def put(self, request):

        if request.data["one_vm_id"] and request.data["new_hostname"]:
            try:

                client_id = request.user.client_id
                self.permission_classes = [
                    IsAuthenticated,
                    HasPermission("manageproduct", client_id),
                ]
                self.check_permissions(request)

                one_vm_id = request.data.get("one_vm_id")
                new_hostname = request.data.get("new_hostname")

                input = {
                    "one_vm_id": one_vm_id,
                    "new_hostname": new_hostname,
                }

                data = opennebula.update_one_hostname(input)

                if data:
                    return Response(data, status=status.HTTP_200_OK)

                return Response(
                    {"An unexpected error occurred please try again later"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            except Exception as e:

                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "message": "The following parameters are required: one_vm_id, vm_id, new_hostname"
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class VMPasswordAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def put(self, request):

        if request.data["one_vm_id"] and request.data["new_password"]:
            try:

                client_id = request.user.client_id
                self.permission_classes = [
                    IsAuthenticated,
                    HasPermission("manageproduct", client_id),
                ]
                self.check_permissions(request)

                one_vm_id = request.data.get("one_vm_id")
                new_hostname = request.data.get("new_password")

                data = opennebula.update_one_password(one_vm_id, new_hostname)

                if data:
                    return Response(data, status=status.HTTP_200_OK)

                return Response(
                    {"An unexpected error occurred please try again later"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            except Exception as e:

                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "message": "The following parameters are required: one_vm_id, new_password"
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class VMControlStateAPIVIEW(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)

    def post(self, request, vm_id):
        """
        Control the state of a VM (poweroff, reboot, terminate, etc).
        Expects JSON body: { "action": "poweroff" }
        """
        try:
            client_id = request.user.client_id
            self.permission_classes = [
                IsAuthenticated,
                HasPermission("manageproduct", client_id),
            ]
            self.check_permissions(request)

            action = request.data.get("action")
            if not action:
                return Response(
                    {"message": "The 'action' parameter is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            result = opennebula.control_vm_state(vm_id, action)

            if result["success"]:
                return Response(result, status=status.HTTP_200_OK)
            else:
                return Response(result, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
