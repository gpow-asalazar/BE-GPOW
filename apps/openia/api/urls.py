from django.urls import path
from apps.openia.api.api import (
    GetOpenIaSharePost,
)

urlpatterns = [
    path('api/generate-post',
         GetOpenIaSharePost.as_view(), name="share-post-generation"),
]
