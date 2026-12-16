from django.contrib import admin

from .models import Disciplina, Pergunta, Resposta, Voto


@admin.register(Disciplina)
class DisciplinaAdmin(admin.ModelAdmin):
    list_display = ('nome', 'sigla', 'cor')
    search_fields = ('nome', 'sigla')
    ordering = ('nome',)


@admin.register(Pergunta)
class PerguntaAdmin(admin.ModelAdmin):
    list_display = (
        'titulo',
        'autor',
        'disciplina',
        'status',
        'visualizacoes',
        'criada_em',
    )
    list_filter = ('status', 'disciplina', 'criada_em')
    search_fields = ('titulo', 'texto', 'autor__username', 'disciplina__nome')
    list_select_related = ('autor', 'disciplina')
    ordering = ('-criada_em',)


@admin.register(Resposta)
class RespostaAdmin(admin.ModelAdmin):
    list_display = ('pergunta', 'autor', 'aceita', 'pontuacao', 'criada_em')
    list_filter = ('aceita', 'criada_em')
    search_fields = (
        'texto',
        'pergunta__titulo',
        'autor__username',
    )
    list_select_related = ('pergunta', 'autor')
    ordering = ('-criada_em',)


@admin.register(Voto)
class VotoAdmin(admin.ModelAdmin):
    list_display = ('resposta', 'usuario', 'valor', 'criado_em')
    list_filter = ('valor', 'criado_em')
    search_fields = (
        'resposta__pergunta__titulo',
        'usuario__username',
    )
    list_select_related = ('resposta', 'usuario')
    ordering = ('-criado_em',)
