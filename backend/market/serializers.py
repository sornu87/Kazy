from rest_framework import serializers
from .models import Address, Message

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
    method = serializers.ChoiceField(choices=["mock","cash","mpesa","emola"])

class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model=Address
        fields=["id","label","text"]
        read_only_fields=["id"]

class MessageInput(serializers.ModelSerializer):
    class Meta:
        model=Message
        fields=["body"]
