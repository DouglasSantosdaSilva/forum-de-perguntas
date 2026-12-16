from django.contrib.auth import get_user_model
from django.db.models import (
    Count,
    ExpressionWrapper,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce

from .models import Pergunta, Resposta


def usuarios_com_estatisticas():
    user_model = get_user_model()

    perguntas = (
        Pergunta.objects.filter(autor_id=OuterRef('pk'))
        .order_by()
        .values('autor_id')
        .annotate(total=Count('pk'))
        .values('total')[:1]
    )
    respostas = (
        Resposta.objects.filter(autor_id=OuterRef('pk'))
        .order_by()
        .values('autor_id')
        .annotate(total=Count('pk'))
        .values('total')[:1]
    )
    respostas_aceitas = (
        Resposta.objects.filter(
            autor_id=OuterRef('pk'),
            aceita=True,
        )
        .order_by()
        .values('autor_id')
        .annotate(total=Count('pk'))
        .values('total')[:1]
    )
    pontuacao_respostas = (
        Resposta.objects.filter(autor_id=OuterRef('pk'))
        .order_by()
        .values('autor_id')
        .annotate(total=Sum('votos__valor'))
        .values('total')[:1]
    )

    return user_model.objects.annotate(
        perguntas_criadas=Coalesce(
            Subquery(perguntas, output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        ),
        respostas_publicadas=Coalesce(
            Subquery(respostas, output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        ),
        respostas_aceitas=Coalesce(
            Subquery(respostas_aceitas, output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        ),
        _pontuacao_respostas=Coalesce(
            Subquery(pontuacao_respostas, output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        ),
    ).annotate(
        reputacao=ExpressionWrapper(
            F('_pontuacao_respostas') + F('respostas_aceitas') * 10,
            output_field=IntegerField(),
        )
    )


def usuarios_para_ranking():
    return (
        usuarios_com_estatisticas()
        .filter(
            Q(perguntas_criadas__gt=0)
            | Q(respostas_publicadas__gt=0)
        )
        .order_by('-reputacao', 'pk')
    )
