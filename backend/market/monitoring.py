"""Process-local aggregate HTTP telemetry. Low-cardinality method/route labels; no tokens or payload."""
from collections import defaultdict
from datetime import timedelta
from threading import Lock
from time import monotonic
from django.utils import timezone
from django.db.models import Count
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .portal import require
from .models import PushDelivery,Complaint
LOCK=Lock()
BUCKETS=(25,50,100,250,500,1000,2500,5000)
METRICS=defaultdict(lambda:{"requests":0,"errors":0,"sum_ms":0.0,"buckets":[0]*(len(BUCKETS)+1)})
START=monotonic()
class RequestMetrics:
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        t=monotonic()
        response=self.get_response(request)
        if request.path.startswith("/api/v1/"):
            # resolver route is a pattern, never a raw path, ID or query string.
            route=getattr(getattr(request,"resolver_match",None),"route",None) or "unmatched"
            method=request.method if request.method in ("GET","POST","PATCH","PUT","DELETE","OPTIONS","HEAD") else "OTHER"
            elapsed=(monotonic()-t)*1000
            with LOCK:
                m=METRICS[(method,route)];m["requests"]+=1;m["errors"]+=int(response.status_code>=500);m["sum_ms"]+=elapsed
                i=next((i for i,b in enumerate(BUCKETS) if elapsed<=b),len(BUCKETS));m["buckets"][i]+=1
        return response

def snapshot():
    with LOCK:
        rows=[]
        for (method,route),m in METRICS.items():
            target=m["requests"]*.95;count=0;p95=None
            for i,n in enumerate(m["buckets"]):
                count+=n
                if count>=target:
                    p95=BUCKETS[i] if i<len(BUCKETS) else None;break
            rows.append({"method":method,"route":route,"requests":m["requests"],"errors":m["errors"],"mean_ms":round(m["sum_ms"]/m["requests"],1),"p95_upper_ms":p95})
    n=sum(r["requests"] for r in rows);errors=sum(r["errors"] for r in rows)
    push=dict(PushDelivery.objects.values("status").annotate(n=Count("pk")).values_list("status","n"))
    stale=PushDelivery.objects.filter(status__in=["PENDING","SENDING","TICKET"],next_at__lt=timezone.now()-timedelta(minutes=5)).count()
    alerts=[]
    if n>=20 and errors/n>=.01:alerts.append("HTTP_5XX_RATE")
    if stale:alerts.append("PUSH_BACKLOG")
    if push.get("FAILED",0):alerts.append("PUSH_FAILED")
    return {"uptime_seconds":round(monotonic()-START),"requests":n,"errors":errors,"routes":sorted(rows,key=lambda x:-x["requests"])[:100],
        "push":push,"stale_push":stale,"open_complaints":Complaint.objects.exclude(status="RESOLVED").count(),"alerts":alerts,"scope":"single-process since restart"}

@api_view(["GET"])
def metrics(request):
    require(request,"operations")
    return Response(snapshot())
