from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Disciplina, Pergunta


User = get_user_model()
STRONG_PASSWORD = 'Forum-Strong-Password-2026!'


class AuthenticationTests(APITestCase):
    def test_registration_creates_regular_user_and_rejects_duplicate_email(self):
        response = self.client.post(
            reverse('cadastro'),
            {
                'nome': 'Ana Silva',
                'email': 'ANA@example.com',
                'senha': STRONG_PASSWORD,
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username='ana@example.com')
        self.assertEqual(user.email, 'ana@example.com')
        self.assertEqual(user.first_name, 'Ana Silva')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertNotIn('senha', response.data)

        duplicate_response = self.client.post(
            reverse('cadastro'),
            {
                'nome': 'Outra Ana',
                'email': 'Ana@Example.com',
                'senha': STRONG_PASSWORD,
            },
            format='json',
        )
        self.assertEqual(
            duplicate_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn('email', duplicate_response.data)

    def test_registration_validates_password(self):
        response = self.client.post(
            reverse('cadastro'),
            {
                'nome': 'Joana',
                'email': 'joana@example.com',
                'senha': '123',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('senha', response.data)
        self.assertFalse(User.objects.filter(email='joana@example.com').exists())

    def test_login_returns_tokens_and_user_and_refresh_returns_access_token(self):
        user = User.objects.create_user(
            username='ana@example.com',
            email='ana@example.com',
            password=STRONG_PASSWORD,
            first_name='Ana Silva',
        )

        response = self.client.post(
            reverse('login'),
            {'username': 'ANA@EXAMPLE.COM', 'password': STRONG_PASSWORD},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(
            response.data['usuario'],
            {
                'id': user.id,
                'nome': 'Ana Silva',
                'email': 'ana@example.com',
                'is_staff': False,
            },
        )

        refresh_response = self.client.post(
            reverse('renovar'),
            {'refresh': response.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_response.data)

    def test_profile_requires_authentication_and_only_updates_name(self):
        user = User.objects.create_user(
            username='ana@example.com',
            email='ana@example.com',
            password=STRONG_PASSWORD,
            first_name='Ana Silva',
        )
        unauthenticated_response = self.client.get(reverse('eu'))
        self.assertEqual(
            unauthenticated_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=user)
        response = self.client.patch(
            reverse('eu'),
            {
                'nome': 'Ana Souza',
                'email': 'alterado@example.com',
                'is_staff': True,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Ana Souza')
        self.assertEqual(user.email, 'ana@example.com')
        self.assertFalse(user.is_staff)
        self.assertEqual(response.data['nome'], 'Ana Souza')

    def test_password_change_requires_current_password_and_valid_new_password(self):
        user = User.objects.create_user(
            username='ana@example.com',
            email='ana@example.com',
            password=STRONG_PASSWORD,
            first_name='Ana Silva',
        )
        self.client.force_authenticate(user=user)

        invalid_current_password = self.client.post(
            reverse('alterar-senha'),
            {'senha_atual': 'wrong-password', 'nova_senha': 'Outra-Strong-Password-2026!'},
            format='json',
        )
        self.assertEqual(
            invalid_current_password.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        invalid_new_password = self.client.post(
            reverse('alterar-senha'),
            {'senha_atual': STRONG_PASSWORD, 'nova_senha': '123'},
            format='json',
        )
        self.assertEqual(
            invalid_new_password.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        response = self.client.post(
            reverse('alterar-senha'),
            {
                'senha_atual': STRONG_PASSWORD,
                'nova_senha': 'Another-Strong-Password-2026!',
            },
            format='json',
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password('Another-Strong-Password-2026!'))


class DisciplinaAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='regular@example.com',
            email='regular@example.com',
            password=STRONG_PASSWORD,
        )
        self.staff_user = User.objects.create_user(
            username='staff@example.com',
            email='staff@example.com',
            password=STRONG_PASSWORD,
            is_staff=True,
        )
        self.disciplina = Disciplina.objects.create(
            nome='Programação Orientada a Serviços',
            sigla='POS',
            cor='#336699',
        )

    def test_list_is_public_and_includes_open_question_count(self):
        for index in range(2):
            Pergunta.objects.create(
                autor=self.user,
                disciplina=self.disciplina,
                titulo=f'Pergunta aberta {index}',
                texto='Conteúdo',
                status=Pergunta.Status.ABERTA,
            )
        Pergunta.objects.create(
            autor=self.user,
            disciplina=self.disciplina,
            titulo='Pergunta resolvida',
            texto='Conteúdo',
            status=Pergunta.Status.RESOLVIDA,
        )

        response = self.client.get(reverse('disciplina-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['nome'], self.disciplina.nome)
        self.assertEqual(response.data['results'][0]['perguntas_abertas'], 2)

    def test_detail_is_public(self):
        response = self.client.get(
            reverse('disciplina-detail', args=[self.disciplina.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.disciplina.pk)
        self.assertEqual(response.data['perguntas_abertas'], 0)

    def test_only_staff_can_create_and_model_validation_is_used(self):
        url = reverse('disciplina-list')
        data = {'nome': 'Banco de Dados', 'sigla': 'BD', 'cor': '#abcdef'}

        anonymous_response = self.client.post(url, data, format='json')
        self.assertEqual(
            anonymous_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.user)
        regular_user_response = self.client.post(url, data, format='json')
        self.assertEqual(
            regular_user_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.staff_user)
        invalid_color_response = self.client.post(
            url,
            {**data, 'cor': 'azul'},
            format='json',
        )
        self.assertEqual(
            invalid_color_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['nome'], data['nome'])
        self.assertEqual(response.data['perguntas_abertas'], 0)

    def test_only_staff_can_update_and_delete(self):
        detail_url = reverse(
            'disciplina-detail',
            args=[self.disciplina.pk],
        )
        self.client.force_authenticate(user=self.user)
        denied_response = self.client.patch(
            detail_url,
            {'nome': 'Nome não autorizado'},
            format='json',
        )
        self.assertEqual(
            denied_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.staff_user)
        put_response = self.client.put(
            detail_url,
            {
                'nome': 'Serviços',
                'sigla': 'SRV',
                'cor': '#123456',
            },
            format='json',
        )
        self.assertEqual(put_response.status_code, status.HTTP_200_OK)
        self.assertEqual(put_response.data['nome'], 'Serviços')

        patch_response = self.client.patch(
            detail_url,
            {'nome': 'Serviços Web'},
            format='json',
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_response.data['nome'], 'Serviços Web')

        delete_response = self.client.delete(detail_url)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Disciplina.objects.filter(pk=self.disciplina.pk).exists())
