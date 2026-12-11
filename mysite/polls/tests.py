import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Question


def create_question(question_text, days):
    """
    Create a question with the given `question_text` and published the
    given number of `days` offset to now (negative for questions published
    in the past, positive for questions that have yet to be published).
    """
    time = timezone.now() + datetime.timedelta(days=days)
    return Question.objects.create(question_text=question_text, pub_date=time)


class QuestionModelTests(TestCase):
    def test_was_published_recently_with_future_question(self):
        """
        was_published_recently() returns False for questions whose pub_date
        is in the future.
        """
        time = timezone.now() + datetime.timedelta(days=30)
        future_question = Question(pub_date=time)
        self.assertIs(future_question.was_published_recently(), False)

    def test_was_published_recently_with_old_question(self):
        """
        was_published_recently() returns False for questions whose pub_date
        is older than 1 day.
        """
        time = timezone.now() - datetime.timedelta(days=1, seconds=1)
        old_question = Question(pub_date=time)
        self.assertIs(old_question.was_published_recently(), False)

    def test_was_published_recently_with_recent_question(self):
        """
        was_published_recently() returns True for questions whose pub_date
        is within the last day.
        """
        time = timezone.now() - datetime.timedelta(
            hours=23, minutes=59, seconds=59
        )
        recent_question = Question(pub_date=time)
        self.assertIs(recent_question.was_published_recently(), True)


class QuestionIndexViewTests(TestCase):
    def test_no_questions(self):
        """
        If no questions exist, an appropriate message is displayed.
        """
        response = self.client.get(reverse("polls:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No polls are available.")
        self.assertQuerySetEqual(response.context["latest_question_list"], [])

    def test_past_question(self):
        """
        Questions with a pub_date in the past are displayed on the
        index page.
        """
        question = create_question(question_text="Past question.", days=-30)
        response = self.client.get(reverse("polls:index"))
        self.assertQuerySetEqual(
            response.context["latest_question_list"],
            [question],
        )

    def test_future_question(self):
        """
        Questions with a pub_date in the future aren't displayed on
        the index page.
        """
        create_question(question_text="Future question.", days=30)
        response = self.client.get(reverse("polls:index"))
        self.assertContains(response, "No polls are available.")
        self.assertQuerySetEqual(response.context["latest_question_list"], [])

    def test_future_question_and_past_question(self):
        """
        Even if both past and future questions exist, only past questions
        are displayed.
        """
        question = create_question(question_text="Past question.", days=-30)
        create_question(question_text="Future question.", days=30)
        response = self.client.get(reverse("polls:index"))
        self.assertQuerySetEqual(
            response.context["latest_question_list"],
            [question],
        )

    def test_two_past_questions(self):
        """
        The questions index page may display multiple questions.
        """
        question1 = create_question(question_text="Past question 1.", days=-30)
        question2 = create_question(question_text="Past question 2.", days=-5)
        response = self.client.get(reverse("polls:index"))
        self.assertQuerySetEqual(
            response.context["latest_question_list"],
            [question2, question1],
        )

    def test_search_filters_published_questions_and_preserves_query(self):
        matching_question = create_question("Favorite COLOR?", days=-1)
        create_question("Favorite food?", days=-2)
        create_question("Favorite color in the future?", days=1)

        response = self.client.get(
            reverse("polls:index"),
            {"q": "color"},
        )

        self.assertQuerySetEqual(
            response.context["latest_question_list"],
            [matching_question],
        )
        self.assertContains(response, 'value="color"')


class QuestionDetailViewTests(TestCase):
    def test_future_question(self):
        """
        The detail view of a question with a pub_date in the future
        returns a 404 not found.
        """
        future_question = create_question(
            question_text="Future question.", days=5
        )
        url = reverse("polls:detail", args=(future_question.id,))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_past_question(self):
        """
        The detail view of a question with a pub_date in the past
        displays the question's text.
        """
        past_question = create_question(question_text="Past Question.", days=-5)
        url = reverse("polls:detail", args=(past_question.id,))
        response = self.client.get(url)
        self.assertContains(response, past_question.question_text)


class QuestionManagementTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="owner",
            password="test-password",
        )
        self.client.force_login(self.user)

    def test_create_question_with_two_choices_and_owner(self):
        response = self.client.post(
            reverse("polls:create"),
            {
                "question_text": "Favorite color?",
                "choice1": "Blue",
                "choice2": "Green",
            },
        )

        self.assertRedirects(response, reverse("polls:index"))
        question = Question.objects.get()
        self.assertEqual(question.owner, self.user)
        self.assertLessEqual(question.pub_date, timezone.now())
        self.assertQuerySetEqual(
            question.choice_set.order_by("choice_text"),
            ["Blue", "Green"],
            transform=lambda choice: choice.choice_text,
        )

    def test_question_can_only_be_deleted_by_its_owner(self):
        other_user = get_user_model().objects.create_user(
            username="other",
            password="test-password",
        )
        question = Question.objects.create(
            question_text="Private question",
            pub_date=timezone.now(),
            owner=other_user,
        )

        response = self.client.post(
            reverse("polls:delete", args=(question.pk,))
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Question.objects.filter(pk=question.pk).exists())

    def test_owner_can_delete_question(self):
        question = Question.objects.create(
            question_text="My question",
            pub_date=timezone.now(),
            owner=self.user,
        )

        response = self.client.post(
            reverse("polls:delete", args=(question.pk,))
        )

        self.assertRedirects(response, reverse("polls:index"))
        self.assertFalse(Question.objects.filter(pk=question.pk).exists())


class RegistrationTests(TestCase):
    def test_root_redirects_to_login(self):
        response = self.client.get("/")

        self.assertRedirects(
            response,
            "/accounts/login/",
            fetch_redirect_response=False,
        )

    def test_registration_creates_user_and_logs_them_in(self):
        response = self.client.post(
            reverse("polls:register"),
            {
                "username": "new-user",
                "password": "Mango-Tree!9876",
            },
        )

        self.assertRedirects(response, reverse("polls:index"))
        user = get_user_model().objects.get(username="new-user")
        self.assertTrue(user.check_password("Mango-Tree!9876"))
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )
