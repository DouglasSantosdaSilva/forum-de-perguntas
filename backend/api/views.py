from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class AuthEndpointNotImplemented(APIView):
    permission_classes = [AllowAny]

    @extend_schema(exclude=True)
    def post(self, request):
        return Response(
            {'detail': 'Este endpoint ainda não foi implementado.'},
            status=501,
        )


class CurrentUserEndpointNotImplemented(APIView):
    permission_classes = [AllowAny]

    @extend_schema(exclude=True)
    def get(self, request):
        return Response(
            {'detail': 'Este endpoint ainda não foi implementado.'},
            status=501,
        )
