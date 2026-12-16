from django.db.models import Count, F, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import (
    AllowAny,
    IsAdminUser,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Disciplina, Pergunta
from .filters import PerguntaFilter
from .permissions import IsPerguntaAuthorOrAdmin
from .serializers import (
    AlterarSenhaSerializer,
    CadastroSerializer,
    DisciplinaSerializer,
    FecharPerguntaSerializer,
    LoginSerializer,
    MensagemSerializer,
    PerguntaReadSerializer,
    PerguntaWriteSerializer,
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


class PerguntaViewSet(viewsets.ModelViewSet):
    queryset = Pergunta.objects.all()
    filterset_class = PerguntaFilter
    search_fields = ('titulo', 'texto')
    ordering_fields = ('criada_em', 'visualizacoes', 'total_respostas')
    ordering = ('-criada_em',)
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return Pergunta.objects.select_related(
            'autor',
            'disciplina',
        ).annotate(total_respostas=Count('respostas'))

    def get_serializer_class(self):
        if self.action == 'fechar':
            return FecharPerguntaSerializer
        if self.action in ('list', 'retrieve'):
            return PerguntaReadSerializer
        return PerguntaWriteSerializer

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'metadata'):
            permission_classes = [AllowAny]
        elif self.action == 'create':
            permission_classes = [IsAuthenticated]
        elif self.action == 'fechar':
            permission_classes = [IsAdminUser]
        elif self.action in ('partial_update', 'destroy'):
            permission_classes = [
                IsAuthenticated,
                IsPerguntaAuthorOrAdmin,
            ]
        else:
            permission_classes = [IsAdminUser]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(autor=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        pergunta = self.get_object()
        Pergunta.objects.filter(pk=pergunta.pk).update(
            visualizacoes=F('visualizacoes') + 1
        )
        pergunta = self.get_queryset().filter(pk=pergunta.pk).first()
        if pergunta is None:
            raise NotFound()
        return Response(self.get_serializer(pergunta).data)

    @extend_schema(
        request=FecharPerguntaSerializer,
        responses={200: MensagemSerializer},
    )
    @action(detail=True, methods=['post'], url_path='fechar')
    def fechar(self, request, pk=None):
        pergunta = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated = Pergunta.objects.filter(
            pk=pergunta.pk,
            status__in=(Pergunta.Status.ABERTA, Pergunta.Status.RESOLVIDA),
        ).update(
            status=Pergunta.Status.FECHADA,
            motivo_fechamento=serializer.validated_data['motivo'],
            atualizada_em=timezone.now(),
        )
        if not updated:
            raise ValidationError({'detail': 'A pergunta já está fechada.'})

        return Response(
            {'mensagem': 'Pergunta fechada com sucesso.'},
            status=status.HTTP_200_OK,
        )
