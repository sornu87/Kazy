from django.urls import path, include
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

@api_view(["GET"])
@permission_classes([AllowAny])
def health(_request):
    """Liveness only: no PII, diagnostics or database credentials."""
    return Response({"status": "ok", "service": "kazy-api"})

urlpatterns = [
    path("api/v1/health", health, name="health"),
    path("api/v1/", include("market.urls")),
]
