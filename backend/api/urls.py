from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DisciplinaViewSet,
    PerguntaViewSet,
    PerfilPublicoView,
    RankingUsuariosView,
    RespostaListaCriacaoView,
    RespostaViewSet,
)

router = DefaultRouter()
router.register('disciplinas', DisciplinaViewSet, basename='disciplina')
router.register('perguntas', PerguntaViewSet, basename='pergunta')
router.register('respostas', RespostaViewSet, basename='resposta')

urlpatterns = [
    path('', include(router.urls)),
    path(
        'perguntas/<int:pergunta_pk>/respostas/',
        RespostaListaCriacaoView.as_view(),
        name='pergunta-respostas',
    ),
    path('usuarios/ranking/', RankingUsuariosView.as_view(), name='usuario-ranking'),
    path('usuarios/<int:pk>/', PerfilPublicoView.as_view(), name='usuario-perfil'),
    path('auth/', include('api.auth_urls')),
]
