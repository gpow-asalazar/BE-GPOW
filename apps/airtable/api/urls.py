from django.urls import path
from apps.airtable.api.api import (
    FeedbackTableApiview,
    AffiliateTableApiview,
    AirtableTablesApiview,
    MigrationRequestTableApiview,
    PartnershipTableApiview,
)

urlpatterns = [
    path('api/user-feedback',
         FeedbackTableApiview.as_view(), name="get-feedback-table"),
    path('api/user-affiliate-record/<str:client_id>',
         AffiliateTableApiview.as_view(), name="get-affiliate-table"),
    path('api/user-affiliate-record/',
         AffiliateTableApiview.as_view(), name="get-affiliate-table"),
    path('api/user-migrate-request/<str:client_id>',
         MigrationRequestTableApiview.as_view(), name="airtable-migration-request"),
    path('api/user-migrate-request',
         MigrationRequestTableApiview.as_view(), name="airtable-migration-request"),
    path('api/user-partnership/<str:client_id>',
         PartnershipTableApiview.as_view(), name="airtable-partnership-request"),
    path('api/user-partnership',
         PartnershipTableApiview.as_view(), name="airtable-partnership-request"),
    path('api/airtable-tables/<str:table_name>',
         AirtableTablesApiview.as_view(), name="get-airtable-table"),
]
