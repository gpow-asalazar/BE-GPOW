from rest_framework import permissions
from apps.whmcsuser.models import Tblusers, TblusersClients


def HasPermission(required_permission, clientId=None):

    class PermissionGuard(permissions.BasePermission):

        def has_permission(self, request, view=None):

            client_id_inRoute = request.resolver_match.kwargs.get(
                'client_id', None)

            # If clientId is passed as parameter in HasPermission fabric function
            if (clientId):
                client_id = clientId

            # If the client_id comes as parameter in the route '/my_route/client_id'
            if (client_id_inRoute):
                client_id = client_id_inRoute

            # print('The owner id is: ', client_id)
            return self.user_has_permission(request.user, required_permission, client_id)

        @staticmethod
        def user_has_permission(user, permission, client_id):
            try:
                # current_userid: Is the id of the table tblusers for the current authenticated user doing the request
                if hasattr(user, 'userid'):
                    current_user_id = user.userid
                else:
                    authenticated_user = Tblusers.objects.filter(
                        email=user).values('id').first()

                    current_user_id = authenticated_user['id']

                if current_user_id:
                    invite = TblusersClients.objects.filter(
                        auth_user_id=current_user_id, client_id=client_id).first()

                    if invite is None:
                        return False

                    if (invite.owner == 1):
                        return True
                    else:
                        permissions = invite.permissions.split(',')

                        return permission in permissions
                else:
                    return False

            except Tblusers.DoesNotExist:
                return False

    return PermissionGuard


'''
WHMCS Permissions

"profile",
"contacts",
"products",
"manageproducts",
"productsso",
"domains",
"managedomains",
"invoices",
"quotes",
"tickets",
"affiliates",
"emails",
"orders"
'''
