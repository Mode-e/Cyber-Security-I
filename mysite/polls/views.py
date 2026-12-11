import logging

from django import forms
from django.contrib.auth import get_user_model, login, password_validation
from django.contrib.auth.decorators import login_required
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.db.models import F
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import generic

from .models import Choice, Question

security_logger = logging.getLogger("security")


class QuestionCreateForm(forms.Form):
    question_text = forms.CharField(max_length=200)
    choice1 = forms.CharField(max_length=200, label="First choice")
    choice2 = forms.CharField(max_length=200, label="Second choice")


class RegistrationForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        validators=[UnicodeUsernameValidator()],
    )
    password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username=username).exists():
            raise forms.ValidationError("That username is already taken.")
        return username

    def clean_password(self):
        password = self.cleaned_data["password"]
        username = self.cleaned_data.get("username")
        if username is None:
            return password
        user = get_user_model()(username=username)
        try:
            password_validation.validate_password(password, user=user)
        except ValidationError as error:
            raise forms.ValidationError(error.messages) from error
        return password


# FLAW 3: Injection (SQL Injection) - User input is interpolated directly into raw SQL
class IndexView(generic.ListView):
    template_name = "polls/index.html"
    context_object_name = "latest_question_list"

    def get_queryset(self):
        """
        Return the last five published questions (not including those set to be
        published in the future).
        """
        query = self.request.GET.get("q", "")
        queryset = Question.objects.filter(pub_date__lte=timezone.now())
        if query:
            queryset = queryset.filter(question_text__icontains=query)
        return queryset.order_by("-pub_date")[:5]
        # if query:
        #    sql = (
        #        "SELECT * FROM polls_question "
        #        f"WHERE pub_date <= '{timezone.now().isoformat()}' "
        #        f"AND question_text LIKE '%{query}%' "
        #        "ORDER BY pub_date DESC LIMIT 5"
        #    )
        #    return list(Question.objects.raw(sql))
        # return Question.objects.filter(pub_date__lte=timezone.now()).order_by(
        #    "-pub_date"
        # )[:5]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.request.GET.get("q", "")
        return context


# FLAW 2: Cryptographic Failures - Storing password in plaintext instead of hashing it
def register(request):
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = get_user_model()(username=form.cleaned_data["username"])
            # user.set_password(form.cleaned_data["password"])
            user.password = form.cleaned_data["password"]
            user.save()
            login(request, user)
            return redirect("polls:index")
    else:
        form = RegistrationForm()

    return render(request, "polls/register.html", {"form": form})


@login_required
def create_question(request):
    if request.method == "POST":
        form = QuestionCreateForm(request.POST)
        if form.is_valid():
            question = Question.objects.create(
                question_text=form.cleaned_data["question_text"],
                pub_date=timezone.now(),
                owner=request.user,
            )
            Choice.objects.create(
                question=question,
                choice_text=form.cleaned_data["choice1"],
            )
            Choice.objects.create(
                question=question,
                choice_text=form.cleaned_data["choice2"],
            )
            return redirect("polls:index")
    else:
        form = QuestionCreateForm()

    return render(request, "polls/create.html", {"form": form})


# FLAW 1: Broken Access Control (IDOR)
# FIX: Import require_POST and uncomment the checks below:
# from django.views.decorators.http import require_POST
@login_required
# @require_POST
def delete_question(request, question_id):
    question = get_object_or_404(Question, pk=question_id)
    # if question.owner_id != request.user.pk:
    #     return HttpResponseForbidden()

    question.delete()
    # FLAW 5: Security Logging and Monitoring Failures
    # security_logger.warning(
    #    "Question deleted: username=%s question_id=%s",
    #    request.user.get_username(),
    #    question.pk,
    # )
    return redirect("polls:index")


class DetailView(generic.DetailView):
    model = Question
    template_name = "polls/detail.html"

    def get_queryset(self):
        """
        Excludes any questions that aren't published yet.
        """
        return Question.objects.filter(pub_date__lte=timezone.now())


class ResultsView(generic.DetailView):
    model = Question
    template_name = "polls/results.html"


def vote(request, question_id):
    question = get_object_or_404(Question, pk=question_id)
    try:
        selected_choice = question.choice_set.get(pk=request.POST["choice"])
    except (KeyError, Choice.DoesNotExist):
        return render(
            request,
            "polls/detail.html",
            {
                "question": question,
                "error_message": "You didn't select a choice.",
            },
        )
    else:
        selected_choice.votes = F("votes") + 1
        selected_choice.save()
        return HttpResponseRedirect(
            reverse("polls:results", args=(question.id,))
        )
