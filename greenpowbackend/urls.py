"""greenpowbackend URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


urlpatterns = [
    path('gpow-admin/', admin.site.urls, name="gpow-admin"),
    path('api/schema/', SpectacularAPIView.as_view(), name="schema"),
    path('api/schema/docs/', SpectacularSwaggerView.as_view(url_name="schema")),
    path('', include('apps.whmcsuser.api.urls')),
    path('', include('apps.whmcpanel.api.urls')),
    path('', include('apps.whmcssupport.api.urls')),
    path('', include('apps.virtualizorvps.api.urls')),
    path('', include('apps.emailsender.api.urls')),
    path('', include('apps.airtable.api.urls')),
    path('', include('apps.domain.api.urls')),
    path('', include('apps.carboncompensation.api.urls')),
    path('', include('apps.openia.api.urls')),
    path('', include('apps.paymentgateway.api.urls')),
    path('backoffice/', include('apps.backoffice.urls')),
    path('', include('apps.opennebula.api.urls'))

    # path('api/user-invitation/<int:client_id>/', UserInvitation.as_view(), name="user_invitation"),
    # path('api/received-invitation/<int:user_id>/', Receivedinvitation.as_view(), name="received_invitation"),
]
