from rest_framework import serializers
from apps.carboncompensation.models import CarbonCompensations, CarbonReport


# tCO2e
class CarbonCompensationSerializer(serializers.ModelSerializer):
    image = serializers.URLField(source="project_image")
    certificate = serializers.URLField(source="certificate_url")
    unit = serializers.SerializerMethodField()

    class Meta:
        model = CarbonCompensations
        fields = (
            "id",
            "project_id",
            "description",
            "project_name",
            "image",
            "country_code",
            "tons",
            "type",
            "unit",
            "compensation_date",
            "certificate",
        )

    def get_unit(self, obj):
        return "tCO2e"


class CarbonReportSerializer(serializers.Serializer):
    domain = serializers.CharField()
    month = serializers.DateField()
    visits = serializers.IntegerField()
    carbon_grams = serializers.FloatField()
    compensation_usd = serializers.FloatField()


class DomainCompensationSerializer(serializers.ModelSerializer):
    domain = serializers.CharField(source="authorized_domain.domain", read_only=True)

    class Meta:
        model = CarbonReport
        fields = [
            "id",
            "domain",  # Acceso indirecto al dominio
            "month",
            "visits",
            "carbon_grams",
            "compensation_usd",
            "certificate_url",
            "invoiceid",
            "reported_at",
        ]
