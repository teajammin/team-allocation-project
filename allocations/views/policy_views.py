"""Views for saved allocation policies and their versions."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from allocations.models import SavedPolicy
from allocations.policies.compare import compare_rule_sets, describe_rule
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
            return redirect('policy_detail', policy_id=policy.id)
    else:
        form = PolicyForm()
    return render(request, 'policy_form.html', {'form': form, 'title': 'New policy'})


@login_required
def policy_detail(request, policy_id):
    """Show one saved policy and every version of its rules, newest first."""
    _require_staff(request.user)
    policy = get_object_or_404(SavedPolicy.visible_to(request.user), id=policy_id)
    versions = []
    for version in policy.versions.select_related('created_by').order_by('-number'):
        versions.append({
            'version': version,
            'rules': [describe_rule(rule) for rule in version.rules],
        })
    return render(request, 'policy_detail.html', {
        'policy': policy,
        'versions': versions,
        'can_edit': policy.owner == request.user,
    })


@login_required
def policy_edit(request, policy_id):
    """Save the owner's changes as a new version, keeping every old version."""
    _require_staff(request.user)
    policy = get_object_or_404(SavedPolicy, id=policy_id, owner=request.user)
    latest = policy.latest_version()
    if request.method == 'POST':
        form = PolicyForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                policy.name = form.cleaned_data['name']
                policy.is_shared = form.cleaned_data['is_shared']
                policy.save()
                rules = form.rules()
                if latest is not None and rules == latest.rules:
                    messages.info(request, 'The rules did not change, so no new version was saved.')
                else:
                    version = policy.save_new_version(rules, request.user, form.cleaned_data['note'])
                    messages.success(request, f'Saved as version {version.number}.')
            return redirect('policy_detail', policy_id=policy.id)
    else:
        form = PolicyForm(initial=PolicyForm.initial_from(policy, latest.rules if latest else []))
    return render(request, 'policy_form.html', {'form': form, 'title': f'Edit {policy.name}'})


@login_required
def policy_compare(request, policy_id):
    """Show what changed between two versions of the same policy."""
    _require_staff(request.user)
    policy = get_object_or_404(SavedPolicy.visible_to(request.user), id=policy_id)
    versions = list(policy.versions.order_by('number'))
    if len(versions) < 2:
        messages.info(request, 'This policy needs at least two versions to compare.')
        return redirect('policy_detail', policy_id=policy.id)
    by_number = {version.number: version for version in versions}
    old = by_number.get(_as_number(request.GET.get('old')), versions[-2])
    new = by_number.get(_as_number(request.GET.get('new')), versions[-1])
    return render(request, 'policy_compare.html', {
        'policy': policy,
        'versions': versions,
        'old': old,
        'new': new,
        'changes': compare_rule_sets(old.rules, new.rules),
    })


def _as_number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
