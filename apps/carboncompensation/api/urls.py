from django.urls import path
from apps.carboncompensation.api.api import (
    MaintenanceReportsAPIView,
    CarbonCertificateAPIView,
    CarbonProjectsAPIVIew,
    CarbonReportView,
    CreateAuthTokenView,
    AddAuthorizedDomainsView,
    GreenSiteValidateTokenAPIView,
    DomainsWithPendingReportsView,
    CreateCarbonOrderAndInvoiceView,
    project_details,
    generate_official_certificate,
    carbon_test,
    get_domain_reports,
)

urlpatterns = [
    path(
        "api/maintenance-reports",
        MaintenanceReportsAPIView.as_view(),
        name="maintenance-reports",
    ),
    path(
        "api/carbon-certificate",
        CarbonCertificateAPIView.as_view(),
        name="carbon-certificate",
    ),
    path(
        "api/carbon-projects", CarbonProjectsAPIVIew.as_view(), name="carbon-projects"
    ),
    path(
        "api/carbon-project-details/<int:project_id>",
        project_details,
        name="carbon-project-details",
    ),
    path(
        "api/generate-official-certificate",
        generate_official_certificate,
        name="generate-official-certificate",
    ),
    path("api/carbon-test/", carbon_test, name="carbon-test"),
    # GreenSites WordPress Plugin urls
    path("api/greensites/token", CreateAuthTokenView.as_view()),
    path(
        "api/greensites/token/<int:client_id>/<int:token_id>",
        CreateAuthTokenView.as_view(),
    ),
    path("api/greensites/token/get/<int:client_id>", CreateAuthTokenView.as_view()),
    path("api/greensites/domain", AddAuthorizedDomainsView.as_view()),
    path("api/greensites/domain/<int:client_id>", AddAuthorizedDomainsView.as_view()),
    path("api/greensites/carbon-report", CarbonReportView.as_view()),
    path(
        "api/greensites/domain-compensations/<int:client_id>/<int:domain_id>",
        get_domain_reports,
    ),
    path(
        "api/greensites/validate-token",
        GreenSiteValidateTokenAPIView.as_view(),
    ),
    path(
        "api/greensites/pending-compensations/<int:client_id>",
        DomainsWithPendingReportsView.as_view(),
    ),
    path(
        "api/greensites/order-compensation/<int:client_id>",
        CreateCarbonOrderAndInvoiceView.as_view(),
    ),
]
