from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"companies", views.CompanyViewSet, basename="company")
router.register(r"sectors", views.SectorViewSet, basename="sector")

urlpatterns = [
    path("", views.graph_page, name="graph-home"),
    path("companies/<int:company_id>/graph/", views.graph_page, name="graph-company"),
    path("sectors/browse/", views.sector_page, name="sector-home"),
    path("sectors/browse/<int:sector_id>/", views.sector_page, name="sector-browse"),
    path("api/", include(router.urls)),
]
