from django.urls import path

from .views import AuthEndpointNotImplemented, CurrentUserEndpointNotImplemented

urlpatterns = [
    path(
        'cadastro/',
        AuthEndpointNotImplemented.as_view(),
        name='cadastro',
    ),
    path(
        'login/',
        AuthEndpointNotImplemented.as_view(),
        name='login',
    ),
    path(
        'renovar/',
        AuthEndpointNotImplemented.as_view(),
        name='renovar',
    ),
    path(
        'eu/',
        CurrentUserEndpointNotImplemented.as_view(),
        name='eu',
    ),
    path(
        'alterar-senha/',
        AuthEndpointNotImplemented.as_view(),
        name='alterar-senha',
    ),
]
