from django.urls import path
from . import views as v
from . import identity as i
from . import verification as k
from . import finance_views as m
from . import portal as a
from . import engagement as e
from . import monitoring as o
urlpatterns=[
    path("auth/otp/request",i.otp_request),path("auth/otp/verify",i.otp_verify),path("auth/refresh",i.refresh),path("auth/logout",i.logout),
    path("me",i.me),path("me/verification",k.status),path("me/documents",k.upload),path("me/verification/submit",k.submit),
    path("operations/verifications",k.queue),path("operations/providers/<slug:pk>/documents/<slug:kind>",k.document),path("operations/providers/<slug:pk>/<slug:decision>",k.decide),path("addresses",v.addresses),path("categories",v.categories),path("services",v.services),
    path("providers",v.providers),path("providers/<slug:pk>",v.provider_detail),path("me/availability",v.availability),
    path("me/provider",v.my_provider),
        path("quotes",v.quotes),path("bookings",v.bookings),path("bookings/<uuid:pk>",v.booking_detail),
    path("bookings/<uuid:pk>/messages",v.messages),
    path("bookings/<uuid:pk>/payments",m.booking_payments),path("payments/<uuid:pk>/simulate",m.simulate_payment),
    path("sandbox/webhooks/<slug:gateway>",m.sandbox_webhook),path("me/wallet",m.wallet),path("me/payouts",m.payouts),
    path("finance/payouts",m.finance_queue),path("finance/payouts/<uuid:pk>/<slug:decision>",m.payout_action),
    path("finance/reconciliation",m.reconciliation),path("bookings/<uuid:pk>/<slug:operation>",v.action),
]

urlpatterns += [
    path("portal/session",a.session),path("portal/customers",a.customers),
    path("portal/customers/<int:pk>/<slug:decision>",a.customer_action),
    path("portal/providers",a.providers),path("portal/categories",a.categories),
    path("portal/bookings",a.bookings),path("portal/bookings/<uuid:pk>",a.booking_detail),
    path("portal/bookings/<uuid:pk>/cancel",a.cancel_booking),
    path("portal/payments",a.payments),path("portal/payouts",a.payouts),
    path("portal/report",a.report),path("portal/audit",a.audit_events),
]

urlpatterns += [
    path("bookings/<uuid:pk>/review",e.review),path("bookings/<uuid:pk>/complaints",e.complaints),
    path("providers/<slug:pk>/reviews",e.provider_reviews),path("me/complaints",e.my_complaints),
    path("portal/monitoring",o.metrics),path("portal/complaints",e.portal_complaints),path("portal/complaints/<uuid:pk>",e.portal_complaint),
    path("me/notifications",e.inbox),path("me/notifications/read-all",e.read_all),
    path("me/notifications/<uuid:pk>/read",e.read_notification),path("me/push-devices",e.devices),
]
# Specific routes must precede the generic booking operation.
generic=next(p for p in urlpatterns if str(p.pattern)=="bookings/<uuid:pk>/<slug:operation>")
urlpatterns.remove(generic);urlpatterns.append(generic)
