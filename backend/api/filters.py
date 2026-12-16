import django_filters
from django.db.models import Exists, OuterRef

from .models import Pergunta, Resposta


class PerguntaFilter(django_filters.FilterSet):
    disciplina = django_filters.NumberFilter(field_name='disciplina_id')
    status = django_filters.ChoiceFilter(choices=Pergunta.Status.choices)
    autor = django_filters.NumberFilter(field_name='autor_id')
    sem_resposta = django_filters.BooleanFilter(method='filter_sem_resposta')

    class Meta:
        model = Pergunta
        fields = ('disciplina', 'status', 'autor')

    def filter_sem_resposta(self, queryset, name, value):
        respostas = Resposta.objects.filter(pergunta_id=OuterRef('pk'))
        if value:
            return queryset.filter(~Exists(respostas))
        return queryset.filter(Exists(respostas))
