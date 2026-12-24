from rest_framework import serializers
from .models import Address, Message

class Register(serializers.Serializer):
    phone = serializers.RegexField(r"^(?:\+258)?\d{9}$")
    name = serializers.CharField(max_length=100)
    password = serializers.CharField(min_length=8,max_length=128,write_only=True)
    consent = serializers.BooleanField()
    code = serializers.CharField(max_length=6)
    def validate_consent(self,value):
        if not value: raise serializers.ValidationError("Consentimento obrigatório.")
        return value

class Login(serializers.Serializer):
    phone = serializers.RegexField(r"^(?:\+258)?\d{9}$")
    password = serializers.CharField(max_length=128,write_only=True)

class QuoteInput(serializers.Serializer):
    service = serializers.SlugField()
    provider = serializers.SlugField()
    hours = serializers.ChoiceField(choices=[2,3,4,5])

class BookingInput(serializers.Serializer):
    quote_id = serializers.UUIDField()
    address_id = serializers.UUIDField()
    date = serializers.DateField()
    time = serializers.TimeField()
    notes = serializers.CharField(max_length=200,allow_blank=True,default="")
    method = serializers.ChoiceField(choices=["mock","cash"])

class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model=Address
        fields=["id","label","text"]
        read_only_fields=["id"]

class MessageInput(serializers.ModelSerializer):
    class Meta:
        model=Message
        fields=["body"]
