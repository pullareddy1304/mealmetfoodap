from django import forms
from django.core.validators import RegexValidator


phone_validator = RegexValidator(
    regex=r'^[6-9]\d{9}$',
    message='Enter a valid 10-digit Indian mobile number.',
)
pincode_validator = RegexValidator(
    regex=r'^\d{6}$',
    message='Enter a valid 6-digit pincode.',
)


class CheckoutForm(forms.Form):
    PAYMENT_CHOICES = [
        ('cod', 'Cash on Delivery (Pay when your meal arrives)'),
        ('razorpay', 'Razorpay Test Mode (UPI / Cards / Netbanking)'),
    ]

    full_name = forms.CharField(
        max_length=120,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
    )
    phone = forms.CharField(
        max_length=15,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10-digit mobile number'}),
    )
    address_line = forms.CharField(
        max_length=300,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Flat/House no., Street, Area'}),
    )
    landmark = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nearby landmark (optional)'}),
    )
    city = forms.CharField(
        max_length=80,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City'}),
    )
    state = forms.CharField(
        max_length=80,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'State'}),
    )
    pincode = forms.CharField(
        max_length=6,
        validators=[pincode_validator],
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '6-digit pincode', 'maxlength': '6'}),
    )
    delivery_notes = forms.CharField(
        max_length=250,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Less spicy, ring bell twice'}),
    )
    save_address = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
    payment_method = forms.ChoiceField(
        choices=PAYMENT_CHOICES,
        initial='cod',
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
    )

    def clean_phone(self):
        digits = ''.join(ch for ch in self.cleaned_data['phone'] if ch.isdigit())
        if len(digits) != 10 or digits[0] not in '6789':
            raise forms.ValidationError('Enter a valid 10-digit Indian mobile number.')
        return digits
