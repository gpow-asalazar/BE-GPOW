from rest_framework import serializers
from apps.whmcsuser.models import TbluserInvites


class UserInvitesSerializer(serializers.ModelSerializer):
    class Meta:
        model = TbluserInvites
        fields = ('id', 'email')
