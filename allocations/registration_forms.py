"""Forms for account-bound student self-registration."""

from django import forms
from django.core.exceptions import ValidationError

from .forms import BootstrapFormMixin
from .models import Student, User
from .student_attributes import ATTRIBUTE_CHOICES, attribute_value


class RegistrationProjectForm(BootstrapFormMixin, forms.Form):
    name = forms.CharField(max_length=200, label='Project name')

    def clean(self):
        cleaned = super().clean()
        if self.files:
            raise ValidationError('Use the CSV project upload to import files; this form creates an empty cohort.')
        return cleaned


class RegistrationInviteForm(BootstrapFormMixin, forms.Form):
    username = forms.CharField(max_length=150, label='Student account username')

    def clean_username(self):
        username = self.cleaned_data['username']
        try:
            self.student_user = User.objects.get(
                username=username, is_student=True, is_active=True, is_superuser=False, is_staff=False,
            )
        except User.DoesNotExist:
            raise ValidationError('Enter an active student account created by an administrator.')
        return username


class StudentRegistrationForm(BootstrapFormMixin, forms.ModelForm):
    """Only self-reported allocation attributes are writable by students."""

    schedule = forms.ChoiceField(required=False, choices=[('', 'Not disclosed')] + ATTRIBUTE_CHOICES['schedule'])
    ambition = forms.ChoiceField(required=False, choices=[('', 'Not disclosed')] + ATTRIBUTE_CHOICES['ambition'])

    class Meta:
        model = Student
        fields = ['first_name', 'last_name', 'gender', 'ethnicity']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ('schedule', 'ambition'):
            self.fields[field].initial = attribute_value(field, (self.instance.extra or {}).get(field)) or ''

    def save(self, commit=True):
        student = super().save(commit=False)
        student.extra = dict(student.extra or {})
        for field in ('schedule', 'ambition'):
            value = self.cleaned_data[field]
            if value:
                student.extra[field] = value
            else:
                student.extra.pop(field, None)
        if commit:
            student.save()
        return student
