"""Bounded loopback-only synthetic authenticated read benchmark, no real user data."""
import argparse,concurrent.futures,json,math,os,time,urllib.request,urllib.parse
p=argparse.ArgumentParser();p.add_argument("--url",default="http://127.0.0.1:8080");p.add_argument("--requests",type=int,default=80);p.add_argument("--concurrency",type=int,default=8);p.add_argument("--p95-ms",type=float,default=1500);a=p.parse_args()
u=urllib.parse.urlsplit(a.url)
if u.scheme!="http" or u.hostname not in ("localhost","127.0.0.1") or u.username or u.password or u.path not in ("","/") or u.query or u.fragment or not 1<=a.requests<=100 or not 1<=a.concurrency<=10:raise SystemExit("Local isolated stack only; bounded load.")
base=a.url.rstrip("/")+"/api/v1"
def req(path,body=None,token=None):
    headers={"Accept":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    if body is not None:headers["Content-Type"]="application/json"
    with urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=10) as r:return json.load(r)
token=os.environ.get("KAZY_LOAD_ACCESS_TOKEN")
if not token:
    password=os.environ["KAZY_DEMO_PASSWORD"]
    c=req("/auth/otp/request",{"phone":"840000001","password":password,"purpose":"login"})
    assert c.get("development_code"),"Only development OTP allowed."
    token=req("/auth/otp/verify",{"challenge_id":c["challenge_id"],"code":c["development_code"]})["access"]
def sample(i):
    t=time.perf_counter()
    try:req("/categories" if i%2==0 else "/providers",token=token);return ((time.perf_counter()-t)*1000,True)
    except Exception:return ((time.perf_counter()-t)*1000,False)
with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as pool:results=list(pool.map(sample,range(a.requests)))
times=sorted(t for t,_ in results);p95=times[math.ceil(.95*len(times))-1];errors=sum(not ok for _,ok in results)
print(json.dumps({"requests":a.requests,"concurrency":a.concurrency,"errors":errors,"p95_ms":round(p95,2),"threshold_ms":a.p95_ms}))
if errors or p95>a.p95_ms:raise SystemExit(1)
