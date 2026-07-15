import requests
from rest_framework.views import APIView
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from apps.emailsender.api import sendgrind
from apps.whmcpanel.api import whmcs
from apps.whmcsuser.models import TbluserInvites, Tblusers, TblusersClients, Tblclients
from apps.whmcpanel.models import Tblhosting
from apps.user.models import CognitoUser
from apps.emailsender.api.serializers import UserInvitesSerializer
from django.utils import timezone
import pandas as pd


class SendInvitationEmailApiView(APIView):

    def get(self, request, token):

        try:
            invite = TbluserInvites.objects.get(
                token=token, accepted_at__isnull=True, deleted_at__isnull=True)

            sender = Tblclients.objects.get(id=invite.client_id)

            try:
                recipient = Tblclients.objects.get(email=invite.email)
                if recipient:
                    isNewUser = False

            except Tblclients.DoesNotExist:
                isNewUser = True

            return Response({'success': 'verified invitation', 'sender': sender.email, 'receiver': invite.email, 'isNewUser': isNewUser}, status=status.HTTP_200_OK)

        except TbluserInvites.DoesNotExist:

            return Response({'error': 'The invitation is not valid'}, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, token):

        new_user = request.user

        try:
            invite = TbluserInvites.objects.get(
                token=token, accepted_at__isnull=True, deleted_at__isnull=True)

            if new_user.email != invite.email:
                return Response({'error': 'Access denied'}, status=status.HTTP_403_FORBIDDEN)

            invited_user_id = Tblusers.objects.filter(
                email=invite.email).values_list('id', flat=True).first()

            new_invited_user = TblusersClients(auth_user_id=invited_user_id, client_id=invite.client_id,
                                               invite_id=invite.id, owner=0, permissions=invite.permissions, created_at=timezone.now(), updated_at=timezone.now())
            new_invited_user.save()
            invite.accepted_at = timezone.now()

            invitator = Tblclients.objects.get(id=invite.client_id)
            invitator_cognitoId = CognitoUser.objects.get(
                email=invitator.email).cognito_id

            invite.save()

            return Response({'success': 'the invitation has been accepted correctly!', 'invitator': invitator_cognitoId}, status=status.HTTP_200_OK)

        except TbluserInvites.DoesNotExist:

            return Response({'error': 'The invitation is not valid'}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request):

        def get_invitation(email_to_invite, client_id):
            try:
                invitation = TbluserInvites.objects.get(
                    email=email_to_invite, client_id=client_id, accepted_at__isnull=True, deleted_at__isnull=True)
                return invitation
            except TbluserInvites.DoesNotExist:
                pass

        email_of_invitator = request.user
        email_to_invite = request.data.get('email', None)
        permissions = request.data.get('permissions', None)

        if not email_to_invite or not permissions:
            return Response({'message': 'The following parameters are required: email, permissions'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            client = Tblclients.objects.get(email=email_of_invitator)
            client_name = f"{client.firstname} {client.lastname}"

            # Check if invitation already exists
            invite = get_invitation(email_to_invite, client.id)
            if (invite):
                return Response({'error': 'You already have an invitation for this email'}, status=status.HTTP_400_BAD_REQUEST)

            invitation_res = whmcs.create_invitation(
                client.id, email_to_invite, permissions)

            if invitation_res['result'] == 'success':
                try:
                    invitation = get_invitation(email_to_invite, client.id)

                    result = sendgrind.send_invite_email(
                        email_to_invite, client_name, invitation.token)

                    if result == 'success':
                        return Response(
                            {'success': 'The invitation has been sent!'}, status=status.HTTP_200_OK)
                    else:
                        return Response(
                            {'Error': 'An error occurred sending the invitation. Please try again'}, status=status.HTTP_200_OK)

                except TbluserInvites.DoesNotExist:
                    return Response({'message': 'The invitation was not found'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({'error': 'Error creating invitation, please try again'}, status=status.HTTP_400_BAD_REQUEST)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, token):

        # In this context token is the ID of the invitation in TbluserInvites
        invitation_id = token

        try:
            invite = TbluserInvites.objects.get(id=invitation_id)
            invite.deleted_at = timezone.now()
            invite.save()

            return Response({'success': 'The invitation has been removed'}, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class PendingInvitationsApiView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        try:
            client = Tblclients.objects.get(email=user)

            pending_invitations = TbluserInvites.objects.filter(
                client_id=client.id, accepted_at__isnull=True, deleted_at__isnull=True)

            pending_invites_serializer = UserInvitesSerializer(
                pending_invitations, many=True)

            return Response(pending_invites_serializer.data, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class RemoveInvitedUserAccessApiView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def delete(self, request, userid):

        user = request.user

        try:
            client = Tblclients.objects.get(email=user)

            access = TblusersClients.objects.get(
                auth_user_id=userid, client_id=client.id)

            access.delete()

            return Response({'success': 'The user has been removed from you account'}, status=status.HTTP_200_OK)

        except requests.exceptions.RequestException as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


'''
This method add users as invited user with all permissions to M2 clients.
I other words, create a relation between the M2 administrator and the client.
If you need to use it, change the manager variable to the M2 admin email that you
want to related with the M2 client and uncomment the code.
'''
# class UserManualAddition(APIView):

#     def post(self, request):

#         manager = 'b2s.jcsancho@gmail.com'
#         permissions = "profile,contacts,products,manageproducts,productsso,domains,managedomains,invoices,quotes,tickets,affiliates,emails,orders"

#         manager_id = Tblusers.objects.get(email=manager).id
#         m2_clients = Tblclients.objects.filter(groupid=1)

#         try:
#             new_invited_users = [
#                 TblusersClients(auth_user_id=manager_id, client_id=m2_client.id,
#                                 invite_id=0, owner=0, permissions=permissions,
#                                 created_at=timezone.now(), updated_at=timezone.now())
#                 for m2_client in m2_clients if m2_client.id != manager_id
#             ]

#             TblusersClients.objects.bulk_create(new_invited_users)

#             # Impresión de resultados
#             for m2_client in m2_clients:
#                 if m2_client.id != manager_id:
#                     print('Adding manager to :', m2_client.id)

#             return Response({'success': 'The users has been added to your account'}, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
