from django.urls import path
# Importaciones de vistas de soporte de WHMCS
from apps.whmcssupport.api.api import (
    KnowledgeBaseCategoryAPIView,
    KnowledgeBaseArticleAPIView,
    KnowledgeBaseArticleByIdAPIView,
    PromoCodeAPIView,
    ServiceTicketAPIView,
    ClientSupportServiceAPIView,
    KnowledgeBaseGPTView,
    ClientTicketsAPIView,
    get_support_departments
)


urlpatterns = [
    path('api/knowledgebase-category',
         KnowledgeBaseCategoryAPIView.as_view(), name="knowledgebase-category"),
    path('api/knowledgebase-article/<int:category_id>',
         KnowledgeBaseArticleAPIView.as_view(), name="knowledgebase-article"),
    path('api/knowledgebase-article-byId/<int:article_id>',
         KnowledgeBaseArticleByIdAPIView.as_view(), name="knowledgebase-article-byId"),
    path('api/check-promo-code/<str:code>',
         PromoCodeAPIView.as_view(), name="check-promo-code"),
    path('api/service-tickets/<int:serviceId>',
         ServiceTicketAPIView.as_view(), name='get-service-ticket'),
    path('api/client-support-services/<str:client_id>',
         ClientSupportServiceAPIView.as_view(), name='client-support-services'),
    path('api/knowledgebase-feed/',
         KnowledgeBaseGPTView.as_view(), name='knowledgebase'),
    path('api/client-support-tickets/<int:client_id>',
         ClientTicketsAPIView.as_view(), name='client-support-tickets'),
    path('api/support-departments',
         get_support_departments, name='support-departments'),
]
