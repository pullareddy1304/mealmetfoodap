from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import DeliveryAddress, Profile


class BootstrapMixin:
    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


class MealMetRegisterForm(BootstrapMixin, UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'placeholder': 'First name'}))
    last_name = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'placeholder': 'Last name'}))
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'}))
    phone = forms.CharField(
        max_length=15,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': '10-digit mobile number'}),
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs['placeholder'] = 'e.g. pullareddy1304 (no spaces)'
        self.fields['username'].widget.attrs['autocomplete'] = 'username'
        self.fields['password1'].widget.attrs['placeholder'] = 'Create a strong password'
        self.fields['password1'].widget.attrs['autocomplete'] = 'new-password'
        self.fields['password2'].widget.attrs['placeholder'] = 'Confirm your password'
        self.fields['password2'].widget.attrs['autocomplete'] = 'new-password'
        self._apply_bootstrap()

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if ' ' in username:
            raise forms.ValidationError('Username cannot contain spaces. Try removing any spaces (e.g., pullareddy1304).')
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already taken. Please choose another one.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_phone(self):
        phone = ''.join(ch for ch in self.cleaned_data['phone'] if ch.isdigit())
        if len(phone) != 10 or phone[0] not in '6789':
            raise forms.ValidationError('Enter a valid 10-digit Indian mobile number starting with 6-9.')
        return phone

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data['username'].strip()
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        user.email = self.cleaned_data['email'].strip().lower()
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.phone = self.cleaned_data['phone']
            profile.save()
        return user


class MealMetLoginForm(BootstrapMixin, AuthenticationForm):
    error_messages = {
        'invalid_login': (
            'Invalid username/email or password. Please check for extra spaces or capitalization and try again.'
        ),
        'inactive': 'This account is inactive.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Username or Email'
        self.fields['username'].widget.attrs['placeholder'] = 'Username or email address'
        self.fields['username'].widget.attrs['autocomplete'] = 'username'
        self.fields['password'].widget.attrs['placeholder'] = 'Password'
        self.fields['password'].widget.attrs['autocomplete'] = 'current-password'
        self._apply_bootstrap()

    def clean(self):
        raw_identifier = (self.cleaned_data.get('username') or '').strip()
        if raw_identifier:
            matched_user = None
            if '@' in raw_identifier:
                matched_user = User.objects.filter(email__iexact=raw_identifier).first()
            else:
                matched_user = User.objects.filter(username__iexact=raw_identifier).first()
            if matched_user:
                self.cleaned_data['username'] = matched_user.username
            else:
                self.cleaned_data['username'] = raw_identifier
        return super().clean()


class UserUpdateForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This email is already in use by another account.')
        return email


class ProfileUpdateForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('phone', 'default_city', 'bio')
        widgets = {
            'bio': forms.TextInput(attrs={'placeholder': 'Short note or food preference'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class DeliveryAddressForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = DeliveryAddress
        fields = ('label', 'recipient_name', 'phone', 'address_line', 'landmark', 'city', 'state', 'pincode', 'is_default')
        widgets = {
            'address_line': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Flat/House no., Building, Street'}),
            'landmark': forms.TextInput(attrs={'placeholder': 'Nearby landmark (optional)'}),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit pincode', 'maxlength': '6'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()
