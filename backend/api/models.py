from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Sum


class Disciplina(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    sigla = models.CharField(max_length=10, unique=True)
    cor = models.CharField(
        max_length=7,
        validators=[
            RegexValidator(
                regex=r'^#[0-9A-Fa-f]{6}$',
                message='Informe uma cor hexadecimal no formato #RRGGBB.',
            )
        ],
    )

    def __str__(self):
        return f'{self.sigla} - {self.nome}'


class Pergunta(models.Model):
    class Status(models.TextChoices):
        ABERTA = 'aberta', 'Aberta'
        RESOLVIDA = 'resolvida', 'Resolvida'
        FECHADA = 'fechada', 'Fechada'

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perguntas',
    )
    disciplina = models.ForeignKey(
        Disciplina,
        on_delete=models.CASCADE,
        related_name='perguntas',
    )
    titulo = models.CharField(max_length=150)
    texto = models.TextField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ABERTA,
    )
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)
    visualizacoes = models.PositiveIntegerField(default=0)
    motivo_fechamento = models.TextField(blank=True)

    def __str__(self):
        return self.titulo


class Resposta(models.Model):
    pergunta = models.ForeignKey(
        Pergunta,
        on_delete=models.CASCADE,
        related_name='respostas',
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='respostas',
    )
    texto = models.TextField()
    aceita = models.BooleanField(default=False)
    criada_em = models.DateTimeField(auto_now_add=True)

    @property
    def pontuacao(self):
        return self.votos.aggregate(total=Sum('valor'))['total'] or 0

    def __str__(self):
        return f'Resposta à pergunta {self.pergunta_id} por {self.autor}'


class Voto(models.Model):
    class Valor(models.IntegerChoices):
        POSITIVO = 1, 'Positivo'
        NEGATIVO = -1, 'Negativo'

    resposta = models.ForeignKey(
        Resposta,
        on_delete=models.CASCADE,
        related_name='votos',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='votos',
    )
    valor = models.IntegerField(choices=Valor.choices)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('resposta', 'usuario'),
                name='unique_vote_per_answer_user',
            ),
            models.CheckConstraint(
                condition=models.Q(valor__in=(1, -1)),
                name='vote_value_is_plus_or_minus_one',
            ),
        ]

    def __str__(self):
        return f'Voto {self.valor:+d} de {self.usuario} na resposta {self.resposta_id}'
