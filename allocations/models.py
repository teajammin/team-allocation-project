from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """A user of the group allocation application.

    AbstractUser already provides username, first_name, last_name, email,
    password and is_superuser (amongst others). We redefine first_name,
    last_name and email so that they are required, and so that no two users
    can share an email address.
    """

    is_student = models.BooleanField(default=False)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField(unique=True)

    class Meta:
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f'{self.get_full_name()} ({self.username})'


class Project(models.Model):
    """A staff-managed allocation project and its current student cohort."""

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'id']

    def __str__(self):
        return self.name


class SavedPolicy(models.Model):
    """A named, reusable set of allocation rules owned by a staff member."""

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_policies')
    name = models.CharField(max_length=200)
    is_shared = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'id']

    def __str__(self):
        return self.name

    @classmethod
    def visible_to(cls, user):
        return cls.objects.filter(models.Q(owner=user) | models.Q(is_shared=True))

    def latest_version(self):
        return self.versions.order_by('-number').first()

    def save_new_version(self, rules, user, note=''):
        latest = self.latest_version()
        number = latest.number + 1 if latest else 1
        return PolicyVersion.objects.create(
            policy=self, number=number, rules=rules, created_by=user, note=note,
        )


class PolicyVersion(models.Model):
    """One read-only version of a saved policy's rules."""

    policy = models.ForeignKey(SavedPolicy, on_delete=models.CASCADE, related_name='versions')
    number = models.PositiveIntegerField()
    rules = models.JSONField(default=list)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='policy_versions')
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['policy', 'number']
        constraints = [
            models.UniqueConstraint(fields=['policy', 'number'], name='unique_version_number_per_policy'),
        ]

    def __str__(self):
        return f'{self.policy.name} v{self.number}'

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError('Policy versions cannot be changed. Save a new version instead.')
        super().save(*args, **kwargs)

    def build_policies(self):
        from allocations.policies.registry import policies_from_list
        return policies_from_list(self.rules)


class Student(models.Model):
    """A student in a project's imported cohort."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='students')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    gender = models.CharField(
        max_length=1, blank=True, null=True,
        choices=[('1', 'Woman'), ('2', 'Man'), ('3', 'Other/Non-binary')],
    )
    ethnicity = models.CharField(
        max_length=1, blank=True, null=True,
        choices=[
            ('1', 'Asian or Asian British'),
            ('2', 'Black, Black British, Caribbean or African'),
            ('3', 'Mixed or multiple ethnic groups'),
            ('4', 'White'), ('5', 'Other ethnic group'),
        ],
    )
    c_score = models.PositiveSmallIntegerField(
        blank=True, null=True, validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    extra = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['last_name', 'first_name', 'email']
        constraints = [
            models.UniqueConstraint(fields=['project', 'email'], name='unique_student_email_per_project'),
        ]

    def __str__(self):
        return f'{self.first_name} {self.last_name} ({self.email})'


FORM_POLICY_LABEL = 'Options chosen on the allocation form'


class AllocationRun(models.Model):
    """A saved outcome of one allocation attempt, with copies of the cohort and rules it used.

    The copies keep the run explainable after the cohort, or a saved policy, changes or is deleted.
    policy_version only links to where the rules came from; the run never reads its rules from it.
    """

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='allocation_runs')
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20)
    message = models.CharField(max_length=300)
    min_team_size = models.PositiveSmallIntegerField()
    max_team_size = models.PositiveSmallIntegerField()
    policies = models.JSONField(default=list)
    teams = models.JSONField(default=list)
    violations = models.JSONField(default=list)
    cohort = models.JSONField(default=list)
    policy_label = models.CharField(max_length=220, default=FORM_POLICY_LABEL)
    policy_version = models.ForeignKey(
        PolicyVersion, on_delete=models.SET_NULL, null=True, blank=True, related_name='allocation_runs',
    )

    class Meta:
        ordering = ['-created_at', '-id']

    @property
    def saved_policy_deleted(self):
        """True if the run used a saved policy that has since been deleted."""
        return self.policy_version_id is None and self.policy_label != FORM_POLICY_LABEL


class RegistrationInvitation(models.Model):
    """An owner-authorized account may register for this project and email only."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='registration_invitations')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='registration_invitations')
    email = models.EmailField()
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['project', 'user'], name='unique_registration_account'),
            models.UniqueConstraint(fields=['project', 'email'], name='unique_registration_email'),
        ]
