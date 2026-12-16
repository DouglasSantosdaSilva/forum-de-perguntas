from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, Sum
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Disciplina, Pergunta, Resposta, Voto


User = get_user_model()


class CadastroSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nome = serializers.CharField(source='first_name', max_length=150)
    email = serializers.EmailField()
    senha = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        email = attrs['email'].strip().lower()
        if User.objects.filter(
            Q(email__iexact=email) | Q(username__iexact=email)
        ).exists():
            raise serializers.ValidationError(
                {'email': 'Este e-mail já está cadastrado.'}
            )

        user = User(
            username=email,
            email=email,
            first_name=attrs['first_name'],
        )
        try:
            password_validation.validate_password(attrs['senha'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'senha': exc.messages}) from exc

        attrs['email'] = email
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            password=validated_data['senha'],
            first_name=validated_data['first_name'],
            is_staff=False,
            is_superuser=False,
        )


class UsuarioBasicoSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source='first_name', max_length=150)

    class Meta:
        model = User
        fields = ('id', 'nome', 'email', 'is_staff')
        read_only_fields = ('id', 'email', 'is_staff')


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        attrs['username'] = attrs['username'].strip().lower()
        data = super().validate(attrs)
        data['usuario'] = UsuarioBasicoSerializer(self.user).data
        return data


class AlterarSenhaSerializer(serializers.Serializer):
    senha_atual = serializers.CharField(write_only=True, trim_whitespace=False)
    nova_senha = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context['request'].user
        if not user.check_password(attrs['senha_atual']):
            raise serializers.ValidationError(
                {'senha_atual': 'A senha atual está incorreta.'}
            )

        try:
            password_validation.validate_password(
                attrs['nova_senha'],
                user=user,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {'nova_senha': exc.messages}
            ) from exc

        return attrs


class DisciplinaSerializer(serializers.ModelSerializer):
    perguntas_abertas = serializers.SerializerMethodField()

    class Meta:
        model = Disciplina
        fields = ('id', 'nome', 'sigla', 'cor', 'perguntas_abertas')
        read_only_fields = ('id', 'perguntas_abertas')

    @extend_schema_field(serializers.IntegerField())
    def get_perguntas_abertas(self, obj):
        if hasattr(obj, 'perguntas_abertas'):
            return obj.perguntas_abertas
        return obj.perguntas.filter(status=Pergunta.Status.ABERTA).count()


class PerguntaAutorSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source='first_name', read_only=True)

    class Meta:
        model = User
        fields = ('id', 'nome')


class DisciplinaResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Disciplina
        fields = ('id', 'nome', 'sigla', 'cor')


class PerguntaSerializerBase(serializers.ModelSerializer):
    autor = PerguntaAutorSerializer(read_only=True)
    total_respostas = serializers.SerializerMethodField()

    @extend_schema_field(serializers.IntegerField())
    def get_total_respostas(self, obj):
        if hasattr(obj, 'total_respostas'):
            return obj.total_respostas
        return obj.respostas.count()


class PerguntaReadSerializer(PerguntaSerializerBase):
    disciplina = DisciplinaResumoSerializer(read_only=True)

    class Meta:
        model = Pergunta
        fields = (
            'id',
            'autor',
            'disciplina',
            'titulo',
            'texto',
            'status',
            'criada_em',
            'atualizada_em',
            'visualizacoes',
            'motivo_fechamento',
            'total_respostas',
        )


class PerguntaWriteSerializer(PerguntaSerializerBase):
    titulo = serializers.CharField(min_length=15, max_length=150)

    class Meta:
        model = Pergunta
        fields = (
            'id',
            'autor',
            'disciplina',
            'titulo',
            'texto',
            'status',
            'criada_em',
            'atualizada_em',
            'visualizacoes',
            'motivo_fechamento',
            'total_respostas',
        )
        read_only_fields = (
            'id',
            'autor',
            'status',
            'criada_em',
            'atualizada_em',
            'visualizacoes',
            'motivo_fechamento',
            'total_respostas',
        )


class FecharPerguntaSerializer(serializers.Serializer):
    motivo = serializers.CharField()


class MensagemSerializer(serializers.Serializer):
    mensagem = serializers.CharField()


class RespostaSerializer(serializers.ModelSerializer):
    autor = PerguntaAutorSerializer(read_only=True)
    pergunta = serializers.PrimaryKeyRelatedField(read_only=True)
    pontuacao = serializers.SerializerMethodField()
    meu_voto = serializers.SerializerMethodField()

    class Meta:
        model = Resposta
        fields = (
            'id',
            'pergunta',
            'autor',
            'texto',
            'criada_em',
            'pontuacao',
            'aceita',
            'meu_voto',
        )
        read_only_fields = (
            'id',
            'pergunta',
            'autor',
            'criada_em',
            'pontuacao',
            'aceita',
            'meu_voto',
        )

    @extend_schema_field(serializers.IntegerField())
    def get_pontuacao(self, obj):
        if hasattr(obj, 'pontuacao_calculada'):
            return obj.pontuacao_calculada
        return obj.votos.aggregate(total=Sum('valor'))['total'] or 0

    @extend_schema_field(serializers.IntegerField())
    def get_meu_voto(self, obj):
        if hasattr(obj, 'meu_voto'):
            return obj.meu_voto

        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return 0
        return obj.votos.filter(usuario=request.user).values_list(
            'valor',
            flat=True,
        ).first() or 0


class VotarRespostaSerializer(serializers.Serializer):
    valor = serializers.ChoiceField(choices=Voto.Valor.choices)


class VotoResultadoSerializer(serializers.Serializer):
    pontuacao = serializers.IntegerField()
    meu_voto = serializers.IntegerField()


class PerfilPublicoSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source='first_name', read_only=True)
    perguntas_criadas = serializers.IntegerField(read_only=True)
    respostas_publicadas = serializers.IntegerField(read_only=True)
    respostas_aceitas = serializers.IntegerField(read_only=True)
    reputacao = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = (
            'id',
            'nome',
            'perguntas_criadas',
            'respostas_publicadas',
            'respostas_aceitas',
            'reputacao',
        )
        read_only_fields = fields


class RankingUsuarioSerializer(serializers.Serializer):
    posicao = serializers.IntegerField()
    id = serializers.IntegerField()
    nome = serializers.CharField()
    reputacao = serializers.IntegerField()
    respostas_aceitas = serializers.IntegerField()
