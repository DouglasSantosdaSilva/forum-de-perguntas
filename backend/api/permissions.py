from rest_framework.permissions import BasePermission

from .models import Pergunta


class IsPerguntaAuthorOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True

        if obj.autor_id != request.user.pk:
            return False

        if view.action == 'partial_update':
            return obj.status == Pergunta.Status.ABERTA

        if view.action == 'destroy':
            return not obj.respostas.exists()

        return False


class IsRespostaAuthorOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True

        return (
            obj.autor_id == request.user.pk
            and obj.pergunta.status == Pergunta.Status.ABERTA
        )


class IsPerguntaAuthor(BasePermission):
    def has_object_permission(self, request, view, obj):
        return (
            obj.pergunta.autor_id == request.user.pk
            and obj.autor_id != request.user.pk
        )
