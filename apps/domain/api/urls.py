from django.urls import path
from apps.domain.api.api import (
    BulkWHoisDomainUpdateAPIView,
    SSlCertification,
    DomainDNSrecordAPIView,
    ServiceSubdomainsAPIView,
    AutosubdomainsAPIView,
    SearchProductByDomainAPIView,
    client_ssl_certs,
    set_approver_email,
    set_app_attribute,
    ClientDomainsView,
    get_domain_verification_status
)

urlpatterns = [
    #     path('api/bulk-whois-update',
    #          BulkWHoisDomainUpdateAPIView.as_view(), name="bulk-whois-update"),
    path('api/ssl-cert',
         SSlCertification.as_view(), name="enom-ssl-certs"),
    path('api/client-ssl/<str:client_id>',
         client_ssl_certs, name="client-ssl-certifications"),
    path('api/ssl-approver-email', set_approver_email, name='set_approver_email'),
    path('api/domain-dns-record/<str:id>', DomainDNSrecordAPIView.as_view(),
         name='domain-dns-record'),
    path('api/service-subdomain/', ServiceSubdomainsAPIView.as_view(),
         name='api/service-subdomains-list'),
    path('api/service-subdomain/<int:serviceid>',
         ServiceSubdomainsAPIView.as_view(), name='service-subdomains-detail'),
    path('api/auto-subdomain/<str:subdomainid>',
         AutosubdomainsAPIView.as_view(), name="autosubdomain"),
    path('api/add-app-attribute', set_app_attribute, name='add-app-attribute'),
    path("api/search-global-product/<str:domain>",
         SearchProductByDomainAPIView.as_view(), name="search-product-by-domain"),
    path("api/get-client-domains/<str:client_id>",
         ClientDomainsView.as_view(), name="get-client-domains"),
    path("api/get-domain-verification/<str:domain>",
         get_domain_verification_status, name="get-domain-verification"),
]
