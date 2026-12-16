from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Disciplina, Pergunta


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
