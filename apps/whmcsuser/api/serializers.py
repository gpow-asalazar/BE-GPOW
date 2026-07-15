from rest_framework import serializers
from apps.whmcsuser.models import  Tblclients, TbluserInvites, TblusersClients


class UserInvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = TbluserInvites
        fields = ('email', 'client_id', 'permissions', 'accepted_at', 'created_at', 'updated_at')

class UserOwnerOfInvitationSerializer(serializers.ModelSerializer):
     class Meta:
        model = Tblclients
        fields = ('id', 'email', 'companyname')


class ReceivedInvitationSerializer(serializers.ModelSerializer):
    user_companyname = serializers.SerializerMethodField()
    user_email = serializers.SerializerMethodField()

    def get_user_companyname(self, obj):
        return obj.user_companyname
    
    def get_user_email(self, obj):
        return obj.user_email
    
    class Meta:
        model = TblusersClients
        fields = ('auth_user_id', 'client_id', 'invite_id', 'permissions', 'user_email', 'user_companyname')