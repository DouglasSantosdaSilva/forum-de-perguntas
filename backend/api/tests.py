from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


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
