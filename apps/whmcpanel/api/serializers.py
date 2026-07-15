from rest_framework import serializers
from apps.whmcpanel.models import Tblhosting, Tblproducts, Tblservers, Tblcreditcards, Tblcancelrequests, Tblinvoices


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblproducts
        fields = '__all__'


class CancelRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblcancelrequests
        fields = '__all__'


class ClientHostingSerializer(serializers.ModelSerializer):

    product_name = serializers.SerializerMethodField()
    product_description = serializers.SerializerMethodField()
    product_type = serializers.SerializerMethodField()
    product_servertype = serializers.SerializerMethodField()
    product_gid = serializers.SerializerMethodField()

    def get_product_name(self, obj):
        return obj.product_name

    def get_product_description(self, obj):
        return obj.product_description

    def get_product_type(self, obj):
        return obj.product_type

    def get_product_servertype(self, obj):
        return obj.product_servertype

    def get_product_gid(self, obj):
        return obj.product_gid

    class Meta:
        model = Tblhosting
        fields = ('id', 'userid', 'orderid', 'packageid', 'regdate', 'domain', 'paymentmethod', 'qty', 'amount', 'billingcycle',
                  'nextduedate', 'nextinvoicedate', 'domainstatus', 'diskusage', 'disklimit', 'bwusage', 'bwlimit', 'created_at', 'product_name', 'product_description',
                  'product_type', 'product_servertype', 'product_gid')


class HostingSerializer(serializers.ModelSerializer):

    model = Tblhosting
    fields = '__all__'


class ServerSerializer(serializers.ModelSerializer):

    model = Tblservers
    fields = '__all__'


class CreditCardSerializer(serializers.ModelSerializer):
    model = Tblcreditcards
    fields = "__all__"


class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tblinvoices
        fields = ('paymentmethod', "updated_at")
