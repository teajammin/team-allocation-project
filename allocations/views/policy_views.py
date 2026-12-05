"""Views for saved allocation policies and their versions."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from allocations.models import SavedPolicy


def _require_staff(user):
    if user.is_student:
        raise PermissionDenied


@login_required
def policy_list(request):
    """List the policies the signed-in staff user owns or that are shared."""
    _require_staff(request.user)
    policies = SavedPolicy.visible_to(request.user).select_related('owner').prefetch_related('versions')
    return render(request, 'policy_list.html', {'policies': policies})
