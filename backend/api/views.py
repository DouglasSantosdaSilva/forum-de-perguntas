from django.db import transaction
from django.db.models import (
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import (
    AllowAny,
    IsAdminUser,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Disciplina, Pergunta, Resposta, Voto
from .filters import PerguntaFilter
from .permissions import (
    IsPerguntaAuthor,
    IsPerguntaAuthorOrAdmin,
    IsRespostaAuthorOrAdmin,
)
from .serializers import (
    AlterarSenhaSerializer,
    CadastroSerializer,
    DisciplinaSerializer,
    FecharPerguntaSerializer,
    LoginSerializer,
    MensagemSerializer,
    PerfilPublicoSerializer,
    PerguntaReadSerializer,
    PerguntaWriteSerializer,
    RankingUsuarioSerializer,
    RespostaSerializer,
    UsuarioBasicoSerializer,
    VotarRespostaSerializer,
    VotoResultadoSerializer,
)
from .user_stats import usuarios_com_estatisticas, usuarios_para_ranking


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

    @extend_schema(responses=UsuarioBasicoSerializer)
    def get(self, request):
        serializer = UsuarioBasicoSerializer(request.user)
        return Response(serializer.data)

    @extend_schema(
        request=UsuarioBasicoSerializer,
        responses=UsuarioBasicoSerializer,
    )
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

    @extend_schema(
        request=AlterarSenhaSerializer,
        responses={204: None},
    )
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

    def perform_destroy(self, instance):
        if instance.perguntas.exists():
            raise ValidationError(
                {'detail': 'Não é possível excluir uma disciplina que possui perguntas.'}
            )
        super().perform_destroy(instance)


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


class RespostaListaCriacaoView(generics.ListCreateAPIView):
    serializer_class = RespostaSerializer
    ordering_fields = ()

    def get_permissions(self):
        if self.request.method in ('GET', 'HEAD', 'OPTIONS'):
            permission_classes = [AllowAny]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_pergunta(self):
        return get_object_or_404(
            Pergunta,
            pk=self.kwargs['pergunta_pk'],
        )

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Resposta.objects.none()

        queryset = Resposta.objects.filter(
            pergunta=self.get_pergunta(),
        ).select_related('autor')
        queryset = queryset.annotate(
            pontuacao_calculada=Coalesce(
                Sum('votos__valor'),
                Value(0),
                output_field=IntegerField(),
            )
        )

        if self.request.user.is_authenticated:
            meu_voto = Voto.objects.filter(
                resposta_id=OuterRef('pk'),
                usuario=self.request.user,
            ).values('valor')[:1]
            queryset = queryset.annotate(
                meu_voto=Coalesce(
                    Subquery(meu_voto, output_field=IntegerField()),
                    Value(0),
                    output_field=IntegerField(),
                )
            )
        else:
            queryset = queryset.annotate(
                meu_voto=Value(0, output_field=IntegerField())
            )

        return queryset.order_by('-aceita', '-pontuacao_calculada', 'criada_em')

    def perform_create(self, serializer):
        with transaction.atomic():
            pergunta = Pergunta.objects.select_for_update().filter(
                pk=self.kwargs['pergunta_pk']
            ).first()
            if pergunta is None:
                raise NotFound('Pergunta não encontrada.')
            if pergunta.status == Pergunta.Status.FECHADA:
                raise ValidationError(
                    {'detail': 'Não é possível responder a uma pergunta fechada.'}
                )
            serializer.save(
                pergunta=pergunta,
                autor=self.request.user,
            )


class RespostaViewSet(
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Resposta.objects.select_related('pergunta', 'autor')
    serializer_class = RespostaSerializer
    http_method_names = ['post', 'patch', 'delete', 'head', 'options']

    def get_permissions(self):
        if self.action == 'metadata':
            permission_classes = [AllowAny]
        elif self.action in ('partial_update', 'destroy'):
            permission_classes = [
                IsAuthenticated,
                IsRespostaAuthorOrAdmin,
            ]
        elif self.action == 'aceitar':
            permission_classes = [IsAuthenticated, IsPerguntaAuthor]
        elif self.action == 'votar':
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == 'votar':
            return VotarRespostaSerializer
        if self.action == 'aceitar':
            return MensagemSerializer
        return RespostaSerializer

    @extend_schema(
        request=None,
        responses={200: MensagemSerializer},
    )
    @action(detail=True, methods=['post'], url_path='aceitar')
    def aceitar(self, request, pk=None):
        resposta = self.get_object()
        with transaction.atomic():
            pergunta = Pergunta.objects.select_for_update().filter(
                pk=resposta.pergunta_id
            ).first()
            if pergunta is None:
                raise NotFound('Pergunta não encontrada.')
            if pergunta.status == Pergunta.Status.FECHADA:
                raise ValidationError(
                    {'detail': 'Não é possível aceitar resposta de pergunta fechada.'}
                )

            resposta = Resposta.objects.select_for_update().filter(
                pk=resposta.pk,
                pergunta=pergunta,
            ).first()
            if resposta is None:
                raise NotFound('Resposta não encontrada.')
            if resposta.autor_id == pergunta.autor_id:
                raise PermissionDenied('Não é permitido aceitar a própria resposta.')

            Resposta.objects.filter(
                pergunta=pergunta,
                aceita=True,
            ).exclude(pk=resposta.pk).update(aceita=False)
            Resposta.objects.filter(pk=resposta.pk).update(aceita=True)
            Pergunta.objects.filter(pk=pergunta.pk).update(
                status=Pergunta.Status.RESOLVIDA,
                atualizada_em=timezone.now(),
            )

        return Response(
            {'mensagem': 'Resposta aceita com sucesso.'},
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        request=VotarRespostaSerializer,
        responses={200: VotoResultadoSerializer},
    )
    @action(detail=True, methods=['post'], url_path='votar')
    def votar(self, request, pk=None):
        resposta = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        valor = serializer.validated_data['valor']

        with transaction.atomic():
            resposta = Resposta.objects.select_for_update().filter(
                pk=resposta.pk
            ).first()
            if resposta is None:
                raise NotFound('Resposta não encontrada.')
            if resposta.autor_id == request.user.pk:
                raise ValidationError(
                    {'detail': 'Não é permitido votar na própria resposta.'}
                )

            voto, criado = Voto.objects.get_or_create(
                resposta=resposta,
                usuario=request.user,
                defaults={'valor': valor},
            )
            if criado:
                meu_voto = valor
            elif voto.valor == valor:
                voto.delete()
                meu_voto = 0
            else:
                Voto.objects.filter(pk=voto.pk).update(valor=valor)
                meu_voto = valor

            pontuacao = (
                Voto.objects.filter(resposta=resposta).aggregate(
                    total=Sum('valor')
                )['total']
                or 0
            )

        return Response(
            {'pontuacao': pontuacao, 'meu_voto': meu_voto},
            status=status.HTTP_200_OK,
        )


class PerfilPublicoView(generics.RetrieveAPIView):
    serializer_class = PerfilPublicoSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def get_queryset(self):
        return usuarios_com_estatisticas()


class RankingUsuariosView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses={200: RankingUsuarioSerializer(many=True)})
    def get(self, request):
        usuarios = usuarios_para_ranking()[:10]
        dados = [
            {
                'posicao': posicao,
                'id': usuario.pk,
                'nome': usuario.first_name,
                'reputacao': usuario.reputacao,
                'respostas_aceitas': usuario.respostas_aceitas,
            }
            for posicao, usuario in enumerate(usuarios, start=1)
        ]
        serializer = RankingUsuarioSerializer(dados, many=True)
        return Response(serializer.data)
