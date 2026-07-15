from rest_framework import serializers
from apps.whmcssupport.models import Tblknowledgebase, Tblclients, TbluserInvites, Tblknowledgebasecats, Tblknowledgebaselinks, Tbltickets


class KnowledgeBaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblknowledgebase
        fields = '__all__'


class KnowledgeBaseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblknowledgebasecats
        fields = '__all__'


class KnowledgeBaseLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblknowledgebaselinks
        fields = '__all__'


class UserInvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = TbluserInvites
        fields = ('email', 'client_id', 'permissions',
                  'accepted_at', 'created_at', 'updated_at')


class UserOwnerOfInvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblclients
        fields = ('id', 'email', 'companyname')


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tbltickets
        fields = ('id', 'title', 'status', 'lastreply')
