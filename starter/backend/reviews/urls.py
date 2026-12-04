from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health),
    # TODO: POST /api/import, GET /api/export/labels.csv (see the brief), plus your own endpoints.
]
