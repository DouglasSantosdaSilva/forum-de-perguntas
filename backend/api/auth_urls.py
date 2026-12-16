from django.urls import path

from .views import (
    AlterarSenhaView,
    CadastroView,
    LoginView,
    RenovarTokenView,
    UsuarioAtualView,
)

urlpatterns = [
    path('cadastro/', CadastroView.as_view(), name='cadastro'),
    path('login/', LoginView.as_view(), name='login'),
    path('renovar/', RenovarTokenView.as_view(), name='renovar'),
    path('eu/', UsuarioAtualView.as_view(), name='eu'),
    path('alterar-senha/', AlterarSenhaView.as_view(), name='alterar-senha'),
]
