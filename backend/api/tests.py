from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Disciplina, Pergunta, Resposta, Voto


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

    def test_cannot_delete_discipline_with_questions(self):
        question = Pergunta.objects.create(
            autor=self.user,
            disciplina=self.disciplina,
            titulo='Pergunta vinculada',
            texto='Conteúdo',
        )
        self.client.force_authenticate(user=self.staff_user)

        response = self.client.delete(
            reverse('disciplina-detail', args=[self.disciplina.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('possui perguntas', response.data['detail'])
        self.assertTrue(
            Disciplina.objects.filter(pk=self.disciplina.pk).exists()
        )
        self.assertTrue(Pergunta.objects.filter(pk=question.pk).exists())


class PerguntaAPITests(APITestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username='author@example.com',
            email='author@example.com',
            password=STRONG_PASSWORD,
            first_name='Autora',
        )
        self.other_user = User.objects.create_user(
            username='other@example.com',
            email='other@example.com',
            password=STRONG_PASSWORD,
            first_name='Outro',
        )
        self.staff_user = User.objects.create_user(
            username='admin@example.com',
            email='admin@example.com',
            password=STRONG_PASSWORD,
            first_name='Admin',
            is_staff=True,
        )
        self.disciplina = Disciplina.objects.create(
            nome='Programação Orientada a Serviços',
            sigla='POS',
            cor='#336699',
        )
        self.pergunta = Pergunta.objects.create(
            autor=self.author,
            disciplina=self.disciplina,
            titulo='Alpha pergunta inicial',
            texto='Texto da pergunta',
        )
        self.list_url = reverse('pergunta-list')
        self.detail_url = reverse(
            'pergunta-detail',
            args=[self.pergunta.pk],
        )

    def test_public_list_contains_question_details_and_response_count(self):
        Resposta.objects.create(
            pergunta=self.pergunta,
            autor=self.other_user,
            texto='Uma resposta',
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        question_data = response.data['results'][0]
        self.assertEqual(question_data['id'], self.pergunta.pk)
        self.assertEqual(question_data['autor']['nome'], 'Autora')
        self.assertEqual(question_data['disciplina']['id'], self.disciplina.pk)
        self.assertEqual(question_data['status'], Pergunta.Status.ABERTA)
        self.assertEqual(question_data['visualizacoes'], 0)
        self.assertEqual(question_data['total_respostas'], 1)
        self.assertIn('criada_em', question_data)

    def test_list_filters_search_and_ordering(self):
        question_with_answers = Pergunta.objects.create(
            autor=self.author,
            disciplina=self.disciplina,
            titulo='Alpha com respostas',
            texto='Resultado de busca',
        )
        for index in range(2):
            Resposta.objects.create(
                pergunta=question_with_answers,
                autor=self.other_user,
                texto=f'Resposta {index}',
            )
        other_discipline = Disciplina.objects.create(
            nome='Banco de Dados',
            sigla='BD',
            cor='#123456',
        )
        Pergunta.objects.create(
            autor=self.other_user,
            disciplina=other_discipline,
            titulo='Pergunta diferente',
            texto='Outro conteúdo',
            status=Pergunta.Status.RESOLVIDA,
        )

        query = (
            f'?disciplina={self.disciplina.pk}'
            f'&status={Pergunta.Status.ABERTA}'
            f'&autor={self.author.pk}'
            '&search=Alpha'
            '&ordering=-total_respostas'
        )
        response = self.client.get(f'{self.list_url}{query}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data['results']
        self.assertEqual(
            [item['id'] for item in results],
            [question_with_answers.pk, self.pergunta.pk],
        )
        self.assertEqual(
            len(self.client.get(f'{self.list_url}?sem_resposta=true').data['results']),
            2,
        )
        unanswered = self.client.get(
            f'{self.list_url}?sem_resposta=true&disciplina={self.disciplina.pk}'
        )
        answered = self.client.get(
            f'{self.list_url}?sem_resposta=false&disciplina={self.disciplina.pk}'
        )
        self.assertEqual(
            [item['id'] for item in unanswered.data['results']],
            [self.pergunta.pk],
        )
        self.assertEqual(
            [item['id'] for item in answered.data['results']],
            [question_with_answers.pk],
        )

    def test_create_requires_authentication_and_ignores_server_managed_fields(self):
        payload = {
            'disciplina': self.disciplina.pk,
            'titulo': 'Nova pergunta de estudante',
            'texto': 'Conteúdo novo',
            'autor': self.other_user.pk,
            'status': Pergunta.Status.FECHADA,
            'visualizacoes': 99,
            'criada_em': '2000-01-01T00:00:00Z',
            'atualizada_em': '2000-01-01T00:00:00Z',
        }
        anonymous_response = self.client.post(
            self.list_url,
            payload,
            format='json',
        )
        self.assertEqual(
            anonymous_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.author)
        response = self.client.post(self.list_url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        question = Pergunta.objects.get(pk=response.data['id'])
        self.assertEqual(question.autor, self.author)
        self.assertEqual(question.status, Pergunta.Status.ABERTA)
        self.assertEqual(question.visualizacoes, 0)
        self.assertNotEqual(
            question.criada_em.isoformat(),
            '2000-01-01T00:00:00+00:00',
        )

    def test_create_validates_minimum_title_length(self):
        self.client.force_authenticate(user=self.author)

        for title, expected_status in (
            ('x' * 14, status.HTTP_400_BAD_REQUEST),
            ('x' * 15, status.HTTP_201_CREATED),
            ('x' * 16, status.HTTP_201_CREATED),
        ):
            with self.subTest(title_length=len(title)):
                response = self.client.post(
                    self.list_url,
                    {
                        'disciplina': self.disciplina.pk,
                        'titulo': title,
                        'texto': 'Conteúdo da pergunta',
                    },
                    format='json',
                )
                self.assertEqual(response.status_code, expected_status)

    def test_patch_rejects_title_shorter_than_minimum(self):
        original_title = self.pergunta.titulo
        self.client.force_authenticate(user=self.author)

        response = self.client.patch(
            self.detail_url,
            {'titulo': 'x' * 14},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.pergunta.refresh_from_db()
        self.assertEqual(self.pergunta.titulo, original_title)

    def test_detail_is_public_and_increments_views_without_touching_timestamps(self):
        original_created = self.pergunta.criada_em
        original_updated = self.pergunta.atualizada_em

        first_response = self.client.get(self.detail_url)
        second_response = self.client.get(self.detail_url)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(first_response.data['visualizacoes'], 1)
        self.assertEqual(second_response.data['visualizacoes'], 2)
        self.pergunta.refresh_from_db()
        self.assertEqual(self.pergunta.criada_em, original_created)
        self.assertEqual(self.pergunta.atualizada_em, original_updated)

    def test_patch_is_limited_to_author_or_staff_and_protected_fields(self):
        self.client.force_authenticate(user=self.other_user)
        denied_response = self.client.patch(
            self.detail_url,
            {'titulo': 'Título não autorizado'},
            format='json',
        )
        self.assertEqual(
            denied_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.author)
        response = self.client.patch(
            self.detail_url,
            {
                'titulo': 'Título editado pelo autor',
                'status': Pergunta.Status.FECHADA,
                'visualizacoes': 500,
                'autor': self.other_user.pk,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pergunta.refresh_from_db()
        self.assertEqual(self.pergunta.titulo, 'Título editado pelo autor')
        self.assertEqual(self.pergunta.status, Pergunta.Status.ABERTA)
        self.assertEqual(self.pergunta.visualizacoes, 0)
        self.assertEqual(self.pergunta.autor, self.author)

        Pergunta.objects.filter(pk=self.pergunta.pk).update(
            status=Pergunta.Status.FECHADA
        )
        closed_author_response = self.client.patch(
            self.detail_url,
            {'titulo': 'Alterar fechada'},
            format='json',
        )
        self.assertEqual(
            closed_author_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.staff_user)
        admin_response = self.client.patch(
            self.detail_url,
            {'titulo': 'Edição administrativa'},
            format='json',
        )
        self.assertEqual(admin_response.status_code, status.HTTP_200_OK)

    def test_delete_requires_author_without_answers_or_staff(self):
        question_with_answer = Pergunta.objects.create(
            autor=self.author,
            disciplina=self.disciplina,
            titulo='Pergunta com resposta',
            texto='Texto',
        )
        Resposta.objects.create(
            pergunta=question_with_answer,
            autor=self.other_user,
            texto='Resposta',
        )
        with_answer_url = reverse(
            'pergunta-detail',
            args=[question_with_answer.pk],
        )

        self.client.force_authenticate(user=self.author)
        denied_for_answer = self.client.delete(with_answer_url)
        self.assertEqual(
            denied_for_answer.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.other_user)
        denied_for_non_author = self.client.delete(self.detail_url)
        self.assertEqual(
            denied_for_non_author.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.author)
        owner_delete = self.client.delete(self.detail_url)
        self.assertEqual(owner_delete.status_code, status.HTTP_204_NO_CONTENT)

        self.client.force_authenticate(user=self.staff_user)
        admin_delete = self.client.delete(with_answer_url)
        self.assertEqual(admin_delete.status_code, status.HTTP_204_NO_CONTENT)

    def test_close_is_staff_only_and_cannot_reopen(self):
        close_url = reverse('pergunta-fechar', args=[self.pergunta.pk])
        self.client.force_authenticate(user=self.author)
        denied_response = self.client.post(
            close_url,
            {'motivo': 'Encerrada'},
            format='json',
        )
        self.assertEqual(
            denied_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.staff_user)
        missing_reason = self.client.post(close_url, {}, format='json')
        self.assertEqual(
            missing_reason.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        response = self.client.post(
            close_url,
            {'motivo': 'Discussão concluída'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('mensagem', response.data)
        self.pergunta.refresh_from_db()
        self.assertEqual(self.pergunta.status, Pergunta.Status.FECHADA)
        self.assertEqual(
            self.pergunta.motivo_fechamento,
            'Discussão concluída',
        )

        reopen_attempt = self.client.patch(
            self.detail_url,
            {'status': Pergunta.Status.ABERTA},
            format='json',
        )
        self.assertEqual(reopen_attempt.status_code, status.HTTP_200_OK)
        self.pergunta.refresh_from_db()
        self.assertEqual(self.pergunta.status, Pergunta.Status.FECHADA)

        repeated_close = self.client.post(
            close_url,
            {'motivo': 'Outro motivo'},
            format='json',
        )
        self.assertEqual(
            repeated_close.status_code,
            status.HTTP_400_BAD_REQUEST,
        )


class RespostaAPITests(APITestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username='question-author@example.com',
            email='question-author@example.com',
            password=STRONG_PASSWORD,
            first_name='Autora da pergunta',
        )
        self.other_user = User.objects.create_user(
            username='answer-author@example.com',
            email='answer-author@example.com',
            password=STRONG_PASSWORD,
            first_name='Autor da resposta',
        )
        self.staff_user = User.objects.create_user(
            username='staff@example.com',
            email='staff@example.com',
            password=STRONG_PASSWORD,
            first_name='Admin',
            is_staff=True,
        )
        self.disciplina = Disciplina.objects.create(
            nome='Programação Orientada a Serviços',
            sigla='POS',
            cor='#336699',
        )
        self.pergunta = Pergunta.objects.create(
            autor=self.author,
            disciplina=self.disciplina,
            titulo='Pergunta para respostas',
            texto='Conteúdo',
        )
        self.list_url = reverse(
            'pergunta-respostas',
            args=[self.pergunta.pk],
        )

    def create_resposta(self, autor=None, **kwargs):
        return Resposta.objects.create(
            pergunta=self.pergunta,
            autor=autor or self.other_user,
            texto=kwargs.pop('texto', 'Texto da resposta'),
            **kwargs,
        )

    def detail_url(self, resposta):
        return reverse('resposta-detail', args=[resposta.pk])

    def test_public_list_orders_accepted_then_score_and_returns_my_vote(self):
        accepted = self.create_resposta(aceita=True)
        higher_score = self.create_resposta(
            autor=self.staff_user,
            texto='Pontuação maior',
        )
        Voto.objects.create(
            resposta=accepted,
            usuario=self.staff_user,
            valor=Voto.Valor.POSITIVO,
        )
        Voto.objects.create(
            resposta=higher_score,
            usuario=self.author,
            valor=Voto.Valor.POSITIVO,
        )
        Voto.objects.create(
            resposta=higher_score,
            usuario=self.other_user,
            valor=Voto.Valor.POSITIVO,
        )

        visitor_response = self.client.get(self.list_url)
        self.assertEqual(visitor_response.status_code, status.HTTP_200_OK)
        visitor_results = visitor_response.data['results']
        self.assertEqual(
            [item['id'] for item in visitor_results],
            [accepted.pk, higher_score.pk],
        )
        self.assertEqual(
            [item['pontuacao'] for item in visitor_results],
            [1, 2],
        )
        self.assertEqual(
            [item['meu_voto'] for item in visitor_results],
            [0, 0],
        )
        for ordering in ('texto', '-texto'):
            ordered_response = self.client.get(
                f'{self.list_url}?ordering={ordering}'
            )
            self.assertEqual(
                [item['id'] for item in ordered_response.data['results']],
                [accepted.pk, higher_score.pk],
            )
        self.assertEqual(visitor_results[0]['autor']['nome'], 'Autor da resposta')
        self.assertEqual(visitor_results[0]['aceita'], True)
        self.assertIn('criada_em', visitor_results[0])

        self.client.force_authenticate(user=self.author)
        authenticated_response = self.client.get(self.list_url)
        self.assertEqual(
            [item['meu_voto'] for item in authenticated_response.data['results']],
            [0, 1],
        )

    def test_create_requires_authentication_and_uses_question_and_user(self):
        payload = {
            'texto': 'Minha resposta',
            'pergunta': self.pergunta.pk + 1,
            'autor': self.author.pk,
            'aceita': True,
            'criada_em': '2000-01-01T00:00:00Z',
        }
        anonymous_response = self.client.post(
            self.list_url,
            payload,
            format='json',
        )
        self.assertEqual(
            anonymous_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        resposta = Resposta.objects.get(pk=response.data['id'])
        self.assertEqual(resposta.pergunta, self.pergunta)
        self.assertEqual(resposta.autor, self.other_user)
        self.assertFalse(resposta.aceita)

        Pergunta.objects.filter(pk=self.pergunta.pk).update(
            status=Pergunta.Status.RESOLVIDA
        )
        resolved_response = self.client.post(
            self.list_url,
            {'texto': 'Resposta após resolução'},
            format='json',
        )
        self.assertEqual(
            resolved_response.status_code,
            status.HTTP_201_CREATED,
        )

        Pergunta.objects.filter(pk=self.pergunta.pk).update(
            status=Pergunta.Status.FECHADA
        )
        closed_response = self.client.post(
            self.list_url,
            {'texto': 'Resposta em pergunta fechada'},
            format='json',
        )
        self.assertEqual(
            closed_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_edit_and_delete_permissions_follow_author_and_question_state(self):
        resposta = self.create_resposta()
        url = self.detail_url(resposta)

        self.client.force_authenticate(user=self.author)
        non_author_response = self.client.patch(
            url,
            {'texto': 'Não sou autor da resposta'},
            format='json',
        )
        self.assertEqual(
            non_author_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.other_user)
        edit_response = self.client.patch(
            url,
            {
                'texto': 'Texto atualizado',
                'pergunta': self.pergunta.pk + 1,
                'autor': self.author.pk,
                'aceita': True,
                'criada_em': '2000-01-01T00:00:00Z',
            },
            format='json',
        )
        self.assertEqual(edit_response.status_code, status.HTTP_200_OK)
        resposta.refresh_from_db()
        self.assertEqual(resposta.texto, 'Texto atualizado')
        self.assertEqual(resposta.pergunta, self.pergunta)
        self.assertEqual(resposta.autor, self.other_user)
        self.assertFalse(resposta.aceita)

        Pergunta.objects.filter(pk=self.pergunta.pk).update(
            status=Pergunta.Status.FECHADA
        )
        blocked_edit = self.client.patch(url, {'texto': 'Bloqueada'}, format='json')
        blocked_delete = self.client.delete(url)
        self.assertEqual(blocked_edit.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(blocked_delete.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.staff_user)
        admin_edit = self.client.patch(url, {'texto': 'Edição administrativa'}, format='json')
        self.assertEqual(admin_edit.status_code, status.HTTP_200_OK)
        admin_delete = self.client.delete(url)
        self.assertEqual(admin_delete.status_code, status.HTTP_204_NO_CONTENT)

    def test_only_question_author_can_accept_non_own_response_atomically(self):
        own_answer = self.create_resposta(autor=self.author, texto='Minha resposta')
        first_answer = self.create_resposta(texto='Primeira resposta')
        second_answer = self.create_resposta(
            autor=self.staff_user,
            texto='Segunda resposta',
        )
        first_answer.aceita = True
        first_answer.save(update_fields=['aceita'])

        self.client.force_authenticate(user=self.author)
        own_response = self.client.post(
            reverse('resposta-aceitar', args=[own_answer.pk]),
            {},
            format='json',
        )
        self.client.force_authenticate(user=self.staff_user)
        non_author_response = self.client.post(
            reverse('resposta-aceitar', args=[second_answer.pk]),
            {},
            format='json',
        )
        self.assertEqual(
            own_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            non_author_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.author)
        accept_response = self.client.post(
            reverse('resposta-aceitar', args=[second_answer.pk]),
            {},
            format='json',
        )
        self.assertEqual(accept_response.status_code, status.HTTP_200_OK)
        first_answer.refresh_from_db()
        second_answer.refresh_from_db()
        self.pergunta.refresh_from_db()
        self.assertFalse(first_answer.aceita)
        self.assertTrue(second_answer.aceita)
        self.assertEqual(self.pergunta.status, Pergunta.Status.RESOLVIDA)

        Pergunta.objects.filter(pk=self.pergunta.pk).update(
            status=Pergunta.Status.FECHADA
        )
        closed_accept = self.client.post(
            reverse('resposta-aceitar', args=[first_answer.pk]),
            {},
            format='json',
        )
        self.assertEqual(closed_accept.status_code, status.HTTP_400_BAD_REQUEST)

    def test_vote_toggle_switch_score_and_reject_self_vote(self):
        resposta = self.create_resposta()
        vote_url = reverse('resposta-votar', args=[resposta.pk])

        unauthenticated_response = self.client.post(
            vote_url,
            {'valor': 1},
            format='json',
        )
        self.assertEqual(
            unauthenticated_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.other_user)
        self_vote_response = self.client.post(
            vote_url,
            {'valor': 1},
            format='json',
        )
        self.assertEqual(
            self_vote_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.client.force_authenticate(user=self.author)
        invalid_vote = self.client.post(
            vote_url,
            {'valor': 0},
            format='json',
        )
        self.assertEqual(invalid_vote.status_code, status.HTTP_400_BAD_REQUEST)

        upvote = self.client.post(vote_url, {'valor': 1}, format='json')
        self.assertEqual(upvote.data, {'pontuacao': 1, 'meu_voto': 1})
        toggle_off = self.client.post(vote_url, {'valor': 1}, format='json')
        self.assertEqual(toggle_off.data, {'pontuacao': 0, 'meu_voto': 0})

        downvote = self.client.post(vote_url, {'valor': -1}, format='json')
        self.assertEqual(downvote.data, {'pontuacao': -1, 'meu_voto': -1})
        switch_vote = self.client.post(vote_url, {'valor': 1}, format='json')
        self.assertEqual(switch_vote.data, {'pontuacao': 1, 'meu_voto': 1})
        self.assertEqual(Voto.objects.filter(resposta=resposta).count(), 1)


class PublicUserStatsAPITests(APITestCase):
    def setUp(self):
        self.disciplina = Disciplina.objects.create(
            nome='Programação Orientada a Serviços',
            sigla='POS',
            cor='#336699',
        )

    def create_user(self, username, nome):
        return User.objects.create_user(
            username=username,
            email=username,
            password=STRONG_PASSWORD,
            first_name=nome,
        )

    def test_public_profile_calculates_counts_and_reputation(self):
        user = self.create_user('profile@example.com', 'Perfil Público')
        voter_one = self.create_user('voter1@example.com', 'Votante Um')
        voter_two = self.create_user('voter2@example.com', 'Votante Dois')
        question_one = Pergunta.objects.create(
            autor=user,
            disciplina=self.disciplina,
            titulo='Primeira pergunta',
            texto='Conteúdo',
        )
        Pergunta.objects.create(
            autor=user,
            disciplina=self.disciplina,
            titulo='Segunda pergunta',
            texto='Conteúdo',
        )
        accepted_answer = Resposta.objects.create(
            pergunta=question_one,
            autor=user,
            texto='Resposta aceita',
            aceita=True,
        )
        other_answer = Resposta.objects.create(
            pergunta=question_one,
            autor=user,
            texto='Outra resposta',
        )
        Voto.objects.create(
            resposta=accepted_answer,
            usuario=voter_one,
            valor=Voto.Valor.POSITIVO,
        )
        Voto.objects.create(
            resposta=accepted_answer,
            usuario=voter_two,
            valor=Voto.Valor.NEGATIVO,
        )
        Voto.objects.create(
            resposta=other_answer,
            usuario=voter_one,
            valor=Voto.Valor.NEGATIVO,
        )

        with self.assertNumQueries(1):
            response = self.client.get(
                reverse('usuario-perfil', args=[user.pk])
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                'id': user.pk,
                'nome': 'Perfil Público',
                'perguntas_criadas': 2,
                'respostas_publicadas': 2,
                'respostas_aceitas': 1,
                'reputacao': 9,
            },
        )
        self.assertNotIn('email', response.data)
        self.assertNotIn('is_staff', response.data)
        missing_user = self.client.get(
            reverse('usuario-perfil', args=[999999])
        )
        self.assertEqual(missing_user.status_code, status.HTTP_404_NOT_FOUND)

    def test_ranking_limits_to_ten_orders_ties_and_excludes_nonparticipants(self):
        participants = [
            self.create_user(f'user{index}@example.com', f'Usuário {index}')
            for index in range(12)
        ]
        questions = [
            Pergunta.objects.create(
                autor=user,
                disciplina=self.disciplina,
                titulo=f'Pergunta de {user.first_name}',
                texto='Conteúdo',
            )
            for user in participants
        ]
        high_reputation_answer = Resposta.objects.create(
            pergunta=questions[0],
            autor=participants[0],
            texto='Resposta aceita',
            aceita=True,
        )
        Voto.objects.create(
            resposta=high_reputation_answer,
            usuario=participants[1],
            valor=Voto.Valor.POSITIVO,
        )
        vote_only_user = self.create_user(
            'vote-only@example.com',
            'Somente votante',
        )
        Voto.objects.create(
            resposta=high_reputation_answer,
            usuario=vote_only_user,
            valor=Voto.Valor.NEGATIVO,
        )
        nonparticipant = self.create_user(
            'nonparticipant@example.com',
            'Sem participação',
        )

        with self.assertNumQueries(1):
            response = self.client.get(reverse('usuario-ranking'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 10)
        self.assertEqual(
            [entry['posicao'] for entry in response.data],
            list(range(1, 11)),
        )
        expected_ids = [participants[0].pk] + sorted(
            user.pk for user in participants[1:]
        )[:9]
        self.assertEqual(
            [entry['id'] for entry in response.data],
            expected_ids,
        )
        self.assertEqual(response.data[0]['reputacao'], 10)
        self.assertEqual(
            [entry['respostas_aceitas'] for entry in response.data],
            [1] + [0] * 9,
        )
        self.assertNotIn(
            vote_only_user.pk,
            [entry['id'] for entry in response.data],
        )
        self.assertNotIn(
            nonparticipant.pk,
            [entry['id'] for entry in response.data],
        )
        self.assertEqual(
            set(response.data[0]),
            {
                'posicao',
                'id',
                'nome',
                'reputacao',
                'respostas_aceitas',
            },
        )

    def test_ranking_openapi_schema_documents_list_response(self):
        response = self.client.get(reverse('schema'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ranking_response = response.data['paths'][
            '/api/usuarios/ranking/'
        ]['get']['responses']['200']
        response_schema = ranking_response['content'][
            'application/json'
        ]['schema']

        self.assertEqual(response_schema['type'], 'array')
        item_schema = response_schema['items']
        component_name = item_schema['$ref'].rsplit('/', 1)[-1]
        self.assertEqual(
            set(
                response.data['components']['schemas'][component_name][
                    'properties'
                ]
            ),
            {
                'posicao',
                'id',
                'nome',
                'reputacao',
                'respostas_aceitas',
            },
        )
