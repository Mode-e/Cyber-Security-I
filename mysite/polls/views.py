from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import generic

from .models import Choice, Question


class QuestionCreateForm(forms.Form):
    question_text = forms.CharField(max_length=200)
    choice1 = forms.CharField(max_length=200, label="First choice")
    choice2 = forms.CharField(max_length=200, label="Second choice")


# Create your views here.
class IndexView(generic.ListView):
    template_name = "polls/index.html"
    context_object_name = "latest_question_list"

    def get_queryset(self):
        """
        Return the last five published questions (not including those set to be
        published in the future).
        """
        return Question.objects.filter(pub_date__lte=timezone.now()).order_by(
            "-pub_date"
        )[:5]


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
