#!/usr/bin/env python3
"""BearingScope: offline rolling-bearing diagnosis demo using only the stdlib."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import cmath, csv, json, math, random, statistics

ROOT = Path(__file__).resolve().parent
N_WINDOW = 1024

def parse_csv(text):
    rows=[]
    for line in text.lstrip('\ufeff').splitlines():
        if not line.strip(): continue
        try: row=next(csv.reader([line], delimiter=';' if line.count(';') > line.count(',') else ','))
        except csv.Error: continue
        vals=[]
        for cell in row:
            try: vals.append(float(cell.strip().replace(',', '.')))
            except (ValueError, AttributeError): pass
        if vals: rows.append(vals)
    if not rows: raise ValueError('No numeric samples found in CSV.')
    two_col=all(len(r)>=2 for r in rows)
    if two_col:
        times=[r[0] for r in rows]; vals=[r[1] for r in rows]
        diffs=[b-a for a,b in zip(times,times[1:]) if b>a]
        fs=1/statistics.median(diffs) if diffs else 12000.0
        if not math.isfinite(fs) or fs<=0: fs=12000.0
    else: vals=[r[-1] for r in rows]; fs=12000.0
    if len(vals)<8: raise ValueError('CSV must contain at least 8 numeric samples.')
    return vals,fs

def fft(x, inverse=False):
    """Iterative radix-2 FFT; pad input to the next power of two."""
    n=1
    while n<len(x): n*=2
    a=[complex(v) for v in x]+[0j]*(n-len(x)); j=0
    for i in range(1,n):
        bit=n>>1
        while j&bit: j^=bit; bit>>=1
        j^=bit
        if i<j: a[i],a[j]=a[j],a[i]
    size=2
    while size<=n:
        root=cmath.exp(1j*((2 if inverse else -2)*math.pi/size))
        for start in range(0,n,size):
            w=1+0j
            for k in range(size//2):
                u=a[start+k]; v=a[start+k+size//2]*w
                a[start+k]=u+v; a[start+k+size//2]=u-v; w*=root
        size*=2
    if inverse: a=[v/n for v in a]
    return a

def gadf(values):
    """Return GADF for a short input; normalize its range to [-1, 1]."""
    if not values: return []
    lo=min(values); hi=max(values)
    x=[0.0 if hi==lo else 2*(v-lo)/(hi-lo)-1 for v in values]
    phi=[math.acos(max(-1,min(1,v))) for v in x]
    return [[math.sin(a-b) for b in phi] for a in phi]

def gaf_image(values, mode='GADF', size=160):
    win=list(values[:N_WINDOW]) or [0.0]
    if len(win)<N_WINDOW: win += [win[-1]]*(N_WINDOW-len(win))
    lo=min(win); hi=max(win)
    x=[0 if hi==lo else 2*(v-lo)/(hi-lo)-1 for v in win]
    phi=[math.acos(max(-1,min(1,v))) for v in x]
    bins=min(size,N_WINDOW); pooled=[]
    for i in range(bins):
        a=i*N_WINDOW//bins; b=(i+1)*N_WINDOW//bins
        pooled.append(sum(phi[a:b])/(b-a))
    if mode.upper()=='GASF': return [[math.cos(a+b) for b in pooled] for a in pooled]
    return [[math.sin(a-b) for b in pooled] for a in pooled]

def envelope_spectrum(values, fs):
    """Hilbert envelope: double positive FFT bins, inverse FFT, then magnitude."""
    n=1
    while n<len(values): n*=2
    mean=sum(values)/len(values); spec=fft([v-mean for v in values]); analytic=[0j]*n
    analytic[0]=spec[0]
    if n%2==0: analytic[n//2]=spec[n//2]
    for k in range(1,n//2): analytic[k]=2*spec[k]
    env=[abs(v) for v in fft(analytic,True)]; avg=sum(env)/len(env)
    es=fft([v-avg for v in env])
    return [(k*fs/n,abs(es[k])/n) for k in range(1,n//2)]

def classify(values, fs, rpm, multipliers):
    spectrum=envelope_spectrum(values,fs); shaft=rpm/60
    freqs={name:shaft*mult for name,mult in multipliers.items()}
    resolution=fs/(1 << (len(values)-1).bit_length()); scores={}
    # Compare each harmonic peak with nearby spectral background. The wider
    # band is +/-15%, excluding the central +/-2.5% target band.
    for name,f0 in freqs.items():
        score=0.0
        for h in range(1,6):
            target=f0*h
            if target>=fs/2: continue
            outer=max(6*resolution,target*.15); inner=max(2.5*resolution,target*.025)
            band=[mag for f,mag in spectrum if abs(f-target)<=outer and abs(f-target)>inner]
            peak=max((mag for f,mag in spectrum if abs(f-target)<=inner),default=0.0)
            floor=statistics.median(band) if band else 1e-12
            score+=(peak/max(floor,1e-12))/h
        scores[name]=score
    winner=max(scores,key=scores.get) if scores else 'Normal'
    ordered=sorted(scores.values(),reverse=True); top=ordered[0] if ordered else 0.0
    runner=ordered[1] if len(ordered)>1 else 0.0
    threshold=18.0
    confidence=100*max(0.0,top-max(runner,threshold))/max(top,1e-12)
    if top<=threshold: winner='Normal'; confidence=100*max(0.0,threshold-top)/threshold
    explanations={'Normal':'No characteristic-frequency band dominates the envelope spectrum.','Outer race':'Energy near BPFO and its harmonics supports an outer-race impact pattern.','Inner race':'Energy near BPFI and its harmonics supports an inner-race impact pattern.','Ball':'Energy near BSF and its harmonics supports a rolling-element impact pattern.'}
    peaks=sorted(spectrum,key=lambda x:x[1],reverse=True)[:8]
    return {'prediction':winner,'confidence':round(min(99.9,confidence),1),'scores':{k:round(v,2) for k,v in scores.items()},'frequencies':freqs,'peaks':[{'frequency':round(f,2),'magnitude':round(m,6)} for f,m in peaks],'explanation':explanations[winner]}

def sample(kind, fs=12000, seconds=1, seed=19):
    """Create deterministic synthetic signals with damped resonance impacts."""
    rng=random.Random(seed+{'Normal':0,'Outer race':1,'Inner race':2,'Ball':3}.get(kind,0)); n=int(fs*seconds); shaft=1750/60
    mult={'Outer race':3.05,'Inner race':4.95,'Ball':1.99}.get(kind); signal=[]
    impulses=[]
    if mult:
        rate=shaft*mult*(2 if kind=='Ball' else 1)
        for k in range(int(seconds*rate)+1):
            tk=k/rate
            if tk<seconds: impulses.append((round(tk*fs),tk))
    for i in range(n):
        t=i/fs; v=.12*rng.gauss(0,1)+.09*math.sin(2*math.pi*shaft*t)+.035*math.sin(4*math.pi*shaft*t)
        for start,tk in impulses:
            age=t-tk
            if 0<=age<300/fs:
                amp=1.0
                if kind=='Inner race': amp*=.5+.5*math.sin(2*math.pi*shaft*tk)
                v+=amp*math.exp(-900*age)*math.sin(2*math.pi*2400*age)
        signal.append(v)
    return signal

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def send_json(self,obj,status=200):
        data=json.dumps(obj,separators=(',',':')).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/sample':
            kind=parse_qs(urlparse(self.path).query).get('kind',['Normal'])[0]
            if kind not in ('Normal','Outer race','Inner race','Ball'): return self.send_json({'error':'Unknown sample kind'},400)
            return self.send_json({'name':kind,'sampling_rate':12000,'values':sample(kind)})
        if path=='/': self.path='/static/index.html'
        return super().do_GET()
    def do_POST(self):
        if urlparse(self.path).path!='/api/analyze': return self.send_json({'error':'Not found'},404)
        try:
            body=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0')))); values=body.get('values'); fs=float(body.get('sampling_rate',12000)); rpm=float(body.get('rpm',1750))
            if not isinstance(values,list) or len(values)<8: raise ValueError('Provide at least 8 samples.')
            values=[float(v) for v in values]
            if any(not math.isfinite(v) for v in values): raise ValueError('Samples must be finite numbers.')
            multipliers={'Outer race':float(body.get('bpfo',3.05)),'Inner race':float(body.get('bpfi',4.95)),'Ball':float(body.get('bsf',1.99))}
            if fs<=0 or rpm<=0 or any(v<=0 for v in multipliers.values()): raise ValueError('Sampling rate, speed and multipliers must be positive.')
            result=classify(values,fs,rpm,multipliers)
            result.update({'sampling_rate':fs,'stats':{'min':min(values),'max':max(values),'rms':math.sqrt(sum(v*v for v in values)/len(values))},'gadf':gaf_image(values,'GADF'),'gasf':gaf_image(values,'GASF')})
            self.send_json(result)
        except (ValueError,TypeError,KeyError,json.JSONDecodeError) as e: self.send_json({'error':str(e)},400)

if __name__=='__main__':
    print('BearingScope running at http://localhost:8000')
    ThreadingHTTPServer(('0.0.0.0',8000),Handler).serve_forever()
