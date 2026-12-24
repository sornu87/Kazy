"""Persistent in-app inbox and transactional push outbox. No external calls inside business transactions."""
from django.conf import settings
from django.utils import timezone
from .models import Notification, PushDevice, PushDelivery

EVENTS={
    "booking_requested":("Nova reserva","Tem um novo pedido de serviço."),
    "booking_updated":("Reserva actualizada","Consulte o estado da sua reserva."),
    "payment_updated":("Pagamento actualizado","Consulte o estado da transacção."),
    "payout_updated":("Levantamento actualizado","Consulte o estado na carteira."),
    "review_received":("Nova avaliação","Recebeu uma avaliação de serviço."),
    "complaint_updated":("Reclamação actualizada","Consulte a sua reclamação."),
    "message_received":("Nova mensagem","Tem uma nova mensagem no Kazy."),
}
def active_devices(user_id):
    return PushDevice.objects.filter(active=True,session__user_id=user_id,session__user__is_active=True,
        session__revoked_at__isnull=True,session__expires_at__gt=timezone.now())
def notify(user_id,kind,reference=""):
    title,body=EVENTS[kind]
    n=Notification.objects.create(user_id=user_id,kind=kind,title=title,body=body,reference=str(reference))
    if settings.KAZY_PUSH_MODE!="disabled":
        PushDelivery.objects.bulk_create([PushDelivery(notification=n,device=d) for d in active_devices(user_id)[:10]],ignore_conflicts=True)
    return n
