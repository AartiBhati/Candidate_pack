from django.conf import settings
from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health(request):
    connection.ensure_connection()
    return Response({"status": "ok", "llm_configured": settings.LLM_CONFIGURED})
