from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


def style_form(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.CheckboxInput):
            css = "form-check-input"
        elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
            css = "form-select"
        else:
            css = "form-control"
        widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None, format=None):
        super().__init__(attrs, format or "%Y-%m-%d")


class TimeInput(forms.TimeInput):
    input_type = "time"

    def __init__(self, attrs=None, format=None):
        super().__init__(attrs, format or "%H:%M")


class DateTimeInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, attrs=None, format=None):
        super().__init__(attrs, format or "%Y-%m-%dT%H:%M")


class StyleMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form(self)


class BModelForm(StyleMixin, forms.ModelForm):
    """Bootstrap-styled ModelForm that knows the current user and can auto-assign an owner field."""

    owner_field = None

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        if self.owner_field and self.user and getattr(self.instance, f"{self.owner_field}_id") is None:
            setattr(self.instance, self.owner_field, self.user)
        return super().save(commit)


class LoginForm(StyleMixin, forms.Form):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))


class MFACodeForm(StyleMixin, forms.Form):
    code = forms.CharField(
        label="6-digit code", min_length=6, max_length=6,
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "autofocus": True}),
    )


class RegisterForm(StyleMixin, UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "role",
                  "student_id", "teacher_id", "staff_id", "guard_id", "department")

    ROLE_ID_FIELDS = {
        "student": "student_id",
        "teacher": "teacher_id",
        "staff": "staff_id",
        "guard": "guard_id",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        public_roles = ("student", "teacher", "staff", "guard")
        self.fields["role"].choices = [(r, l) for r, l in User.Role.choices if r in public_roles]
        self.fields["role"].label = "Account type"
        self.fields["role"].help_text = "Choose the role that matches your campus identity."
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        for field_name in self.ROLE_ID_FIELDS.values():
            self.fields[field_name].required = False
            self.fields[field_name].label = {
                "student_id": "Student ID", "teacher_id": "Teacher ID",
                "staff_id": "Staff ID", "guard_id": "Security Guard ID",
            }[field_name]
        for field_name in ("student_id", "teacher_id", "staff_id", "guard_id"):
            self.fields[field_name].help_text = "Enter the ID issued by your institution."

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        required_field = self.ROLE_ID_FIELDS.get(role)
        if not required_field:
            self.add_error("role", "Please select a valid account type.")
            return cleaned
        value = cleaned.get(required_field)
        if not value:
            self.add_error(required_field, "This ID is required for the selected account type.")
        for field_name in self.ROLE_ID_FIELDS.values():
            if field_name != required_field:
                cleaned[field_name] = None
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_approved = user.role == "student"
        if commit:
            user.save()
        return user


class AdminUserCreateForm(StyleMixin, UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "role", "student_id", "teacher_id", "staff_id", "guard_id", "department")


class ProfileForm(BModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "address", "department", "program", "batch", "photo"]


class AdminUserForm(BModelForm):
    unlock = forms.BooleanField(required=False, label="Unlock account / clear failed logins")
    reset_mfa = forms.BooleanField(required=False, label="Reset MFA (user must enrol again)")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "student_id", "teacher_id", "staff_id", "guard_id", "department",
                  "is_active", "is_approved"]

    def clean(self):
        data = super().clean()
        if self.instance.pk and self.user and self.instance.pk == self.user.pk:
            if data.get("role") != "admin" or not data.get("is_active"):
                raise forms.ValidationError("You cannot demote or deactivate your own account.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("unlock"):
            user.failed_attempts = 0
            user.locked_until = None
        if self.cleaned_data.get("reset_mfa"):
            user.mfa_enabled = False
            user.mfa_secret = ""
        if commit:
            user.save()
        return user
