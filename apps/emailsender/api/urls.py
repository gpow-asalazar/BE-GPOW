from django.urls import path
from apps.emailsender.api.api import (
    SendInvitationEmailApiView,
    PendingInvitationsApiView,
    RemoveInvitedUserAccessApiView,
    #UserManualAddition
)

urlpatterns = [
    path('api/user-invitation/<str:token>',
         SendInvitationEmailApiView.as_view(), name="get-user-invitation"),
    path('api/user-invitation',
         SendInvitationEmailApiView.as_view(), name="user-invitation"),
    path('api/pending-invitations',
         PendingInvitationsApiView.as_view(), name='get-pending-invitations'),
    path('api/remove-invited-access/<int:userid>',
         RemoveInvitedUserAccessApiView.as_view(), name="remove-access-for-invited-user"),
     #    path('api/add-user-to-client',
     #         UserManualAddition.as_view(), name="add-user-to-client")

]
