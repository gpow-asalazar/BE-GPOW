import boto3
import environ
from botocore.exceptions import ClientError
from django import forms
from django.contrib import admin
from django.utils.html import format_html
from django.contrib.auth.models import Group
from .forms import CarbonCompensationsAdminForm
from .models import CarbonCalculations, CarbonCompensations, CarbonZones, CarbonServerZones
from django.contrib.admin.models import LogEntry, ADDITION
from django.contrib.contenttypes.models import ContentType
from apps.whmcpanel.models import Tblservers

env = environ.Env()
# reading .env file
environ.Env.read_env()

s3 = boto3.client(
    's3',
    aws_access_key_id=env('AWS_ACCESS_KEY'),
    aws_secret_access_key=env('AWS_ACCESS_SECRET')
)

bucket_name = 'carbon-calculations'


class CarbonCompensationsInline(admin.TabularInline):
    model = CarbonCompensations
    extra = 1


class CarbonCalculationsAdmin(admin.ModelAdmin):
    inlines = [CarbonCompensationsInline]

    def has_csv_files(self, obj):

        directory_name = obj.calculation_date.strftime('%Y-%m-%d')
        try:
            files = []
            response = s3.list_objects_v2(
                Bucket=bucket_name, Prefix=f'{directory_name}/')
            if 'Contents' in response:
                for file in response['Contents']:
                    if (file['Key'].endswith('.csv')):
                        files.append(file['Key'])
                return files
        except Exception as e:
            pass
        return files

    def download_csv_files(self, obj):
        files = self.has_csv_files(obj)
        if len(files) > 0:
            links = ''
            for file in files:
                try:
                    response = s3.generate_presigned_url(
                        'get_object', Params={'Bucket': bucket_name, 'Key': file}, ExpiresIn=3600)

                    links += format_html('<a href="{0}">{1}</a><br>',
                                         response, file.split('/')[-1])
                except ClientError as e:
                    print(f'Error {str(e)}')
            return format_html(links)
        else:
            return ''

    download_csv_files.short_description = "Download CSV Files"

    readonly_fields = ['download_csv_files']

    def log_addition(self, request, object, message):
        pass

    def log_change(self, request, object, message):
        pass

    def log_deletion(self, request, object, object_repr):
        pass


class CarbonCompensationsAdmin(admin.ModelAdmin):
    def log_addition(self, request, object, message):
        pass

    def log_change(self, request, object, message):
        pass

    def log_deletion(self, request, object, object_repr):
        pass


class CarbonZonesAdmin(admin.ModelAdmin):
    def log_addition(self, request, object, message):
        pass

    def log_change(self, request, object, message):
        pass

    def log_deletion(self, request, object, object_repr):
        pass


class CarbonZonesInline(admin.TabularInline):
    model = CarbonZones
    extra = 1


class ServersInline(admin.TabularInline):
    model = Tblservers
    extra = 1


class ServerZonesAdmin(admin.ModelAdmin):
    # inlines = [CarbonZonesInline, ServersInline]
    def log_addition(self, request, object, message):
        pass

    def log_change(self, request, object, message):
        pass

    def log_deletion(self, request, object, object_repr):
        pass


# Register your models here.
admin.site.register(CarbonCalculations, CarbonCalculationsAdmin)
admin.site.register(CarbonCompensations, CarbonCompensationsAdmin)
admin.site.register(CarbonZones, CarbonZonesAdmin)
admin.site.register(CarbonServerZones, ServerZonesAdmin)

admin.site.disable_action('delete_selected')

admin.site.unregister(Group)
