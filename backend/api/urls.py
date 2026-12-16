from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DisciplinaViewSet, PerguntaViewSet

router = DefaultRouter()
router.register('disciplinas', DisciplinaViewSet, basename='disciplina')
router.register('perguntas', PerguntaViewSet, basename='pergunta')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/', include('api.auth_urls')),
]
