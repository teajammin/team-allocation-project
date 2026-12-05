"""Views for saved allocation policies and their versions."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render

from allocations.models import SavedPolicy
from allocations.policy_forms import PolicyForm


def _require_staff(user):
    if user.is_student:
        raise PermissionDenied


@login_required
def policy_list(request):
    """List the policies the signed-in staff user owns or that are shared."""
    _require_staff(request.user)
    policies = SavedPolicy.visible_to(request.user).select_related('owner').prefetch_related('versions')
    return render(request, 'policy_list.html', {'policies': policies})


@login_required
def policy_create(request):
    """Create a saved policy and store its rules as version 1."""
    _require_staff(request.user)
    if request.method == 'POST':
        form = PolicyForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                policy = SavedPolicy.objects.create(
                    owner=request.user,
                    name=form.cleaned_data['name'],
                    is_shared=form.cleaned_data['is_shared'],
                )
                policy.save_new_version(form.rules(), request.user, form.cleaned_data['note'])
            messages.success(request, 'Policy saved as version 1.')
            return redirect('policy_list')
    else:
        form = PolicyForm()
    return render(request, 'policy_form.html', {'form': form})
