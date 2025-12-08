from django.urls import path

from api.views import transcribe

urlpatterns = [
    path("transcribe", transcribe)
]