from django.urls import path, include
from django.db import connection, DatabaseError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

@api_view(["GET"])
@permission_classes([AllowAny])
def health(_request):
    """Liveness only: no PII, diagnostics or database credentials."""
    return Response({"status": "ok", "service": "kazy-api"})

@api_view(["GET"])
@permission_classes([AllowAny])
def ready(_request):
    """Readiness depends on the DB; do not disclose connection details."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            if cursor.fetchone() != (1,):
                return Response({"status": "unavailable"}, status=503)
    except DatabaseError:
        return Response({"status": "unavailable"}, status=503)
    return Response({"status": "ready", "service": "kazy-api"})

urlpatterns = [
    path("api/v1/health", health, name="health"),
    path("api/v1/ready", ready, name="ready"),
    path("api/v1/", include("market.urls")),
]
