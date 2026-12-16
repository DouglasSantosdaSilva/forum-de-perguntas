from django.db.models import Count, Q
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Disciplina, Pergunta
from .serializers import (
    AlterarSenhaSerializer,
    CadastroSerializer,
    DisciplinaSerializer,
    LoginSerializer,
    UsuarioBasicoSerializer,
)


class CadastroView(generics.CreateAPIView):
    serializer_class = CadastroSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


class RenovarTokenView(TokenRefreshView):
    permission_classes = [AllowAny]
    authentication_classes = []


class UsuarioAtualView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UsuarioBasicoSerializer(request.user)
        return Response(serializer.data)

    def patch(self, request):
        serializer = UsuarioBasicoSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class AlterarSenhaView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AlterarSenhaSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data['nova_senha'])
        user.save(update_fields=['password'])

        return Response(status=status.HTTP_204_NO_CONTENT)


class DisciplinaViewSet(viewsets.ModelViewSet):
    serializer_class = DisciplinaSerializer
    queryset = Disciplina.objects.all()
    filterset_fields = ('nome', 'sigla')
    search_fields = ('nome', 'sigla')
    ordering_fields = ('nome', 'sigla')
    ordering = ('nome',)

    def get_queryset(self):
        return Disciplina.objects.annotate(
            perguntas_abertas=Count(
                'perguntas',
                filter=Q(perguntas__status=Pergunta.Status.ABERTA),
            )
        )

    def get_permissions(self):
        permission_classes = (
            [AllowAny]
            if self.action in ('list', 'retrieve')
            else [IsAdminUser]
        )
        return [permission() for permission in permission_classes]
