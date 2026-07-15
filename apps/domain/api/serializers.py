from rest_framework import serializers
from apps.domain.models import AutoSubdomains, ServiceSubdomains


class AutoSubdomainsSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source='id.hex')

    class Meta:
        model = AutoSubdomains
        fields = ('id', 'subdomain_name', 'created_at')


class ServiceSubdomainsSerializer(serializers.ModelSerializer):
    autosubdomain = AutoSubdomainsSerializer(
        source='autosubdomainid', read_only=True)

    class Meta:
        model = ServiceSubdomains
        fields = ('id', 'autosubdomain', 'serviceid',
                  'nameservers', 'created_at')
