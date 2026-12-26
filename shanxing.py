"""ShanXing: render a trail on a luminous terrain mesh, fully offline."""
import argparse
import io
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageDraw

def bil(img,x,y):
    xx=np.clip(x,0,img.shape[1]-1.001)
    yy=np.clip(y,0,img.shape[0]-1.001)
    i,j=xx.astype('i'),yy.astype('i')
    a,b=(xx-i).astype('f'),(yy-j).astype('f')
    return (img[j,i]*(1-a)+img[j,i+1]*a)*(1-b)+(img[j+1,i]*(1-a)+img[j+1,i+1]*a)*b
def smooth(h,n):
    for i in range(n):
        for a in [0,1]:
            h=(np.roll(h,1,a)+np.roll(h,-1,a)+2*h)*.25
    return h
def blur(l,r):
    return np.array(Image.fromarray(np.clip(l,0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(r)),dtype='f')
def sm(a,km):
    return np.fft.irfft(np.fft.rfft(a)*np.exp(-2*np.pi**2*np.fft.rfftfreq(len(a),R/len(a))**2*km**2),n=len(a))

def prepare(gpx=None, dem=None):
    global grid, camera, R, r, x, y, z
    if gpx:
        segments = [v for v in ET.parse(gpx).iter() if v.tag.split('}')[-1]=='trkseg']
        if len(segments)!=1:
            raise ValueError('Use a single GPX track segment.')
        pts = [(float(p.attrib['lon']),float(p.attrib['lat'])) for p in segments[0] if p.tag.split('}')[-1]=='trkpt']
        if len(pts)<2:
            raise ValueError('GPX needs two or more track points.')
        lon,lat=np.array(pts).T
        tx=(lon-(lon.min()+lon.max())/2)*111.195*np.cos(np.radians(lat.mean()))
        ty=(lat-(lat.min()+lat.max())/2)*111.195
        if max(np.ptp(tx),np.ptp(ty))>20:
            raise ValueError('Use a local route spanning at most 20 km per axis.')
    else:
        phase=np.linspace(0,2*np.pi,1201)
        tx=6*np.cos(phase)+1.15*np.sin(5*phase)
        ty=5*np.sin(phase)+1.35*np.cos(4*phase)
    dist=np.r_[0,np.cumsum(np.hypot(np.diff(tx),np.diff(ty)))]
    R=dist[-1]
    if not np.isfinite(R) or R<.1:
        raise ValueError('Track must be at least 100 m.')
    r=np.linspace(0,R,10001)
    x,y=np.interp(r,dist,tx),np.interp(r,dist,ty)
    Xg,Yg=np.meshgrid(np.arange(-24,24,.04),np.arange(-19,24,.04))
    if dem:
        g=np.load(dem,allow_pickle=False)
        if g.shape!=Xg.shape or not np.isfinite(g).all():
            raise ValueError('Expected a finite (1075,1200) elevation array.')
        g=g.astype('f')/1000
    else:
        # Seeded procedural ridges and valleys, no real-world coordinates.
        rng=np.random.default_rng(134)
        g=np.zeros_like(Xg)
        for freq in (.65,1.3,2.6,5.2,10.4):
            for angle,offset in rng.uniform(0,2*np.pi,(6,2)):
                g+=np.cos(freq*(Xg*np.sin(angle)+Yg*np.cos(angle))+offset)*.105/freq
        g=.25+1.05*np.exp(-abs(g)*2.7)
    g=smooth(g.astype('f')*1.25,4)
    b,a=np.gradient(g,.04)
    grid={'h':g,'light':np.clip(.62+.32*g+.46*a-.34*b,.3,1.55)}
    z=bil(g,(x+24)/.04,(y+19)/.04)
    camera=[sm(a,min(1.85,R/14)) for a in [x,y,z]]

Y,X=np.ogrid[:480,:320]
def project(a,b,h):
    dep=np.maximum(1,b*.96-h*.28)
    return 160+265*a/dep,235-265*(b*.28+h*.96)/dep,dep
seeds=np.random.default_rng(184).random((6,245))
def ramp(a):
    a=np.clip(a,0,1)
    return a*a*(3-2*a)
def render(i,scale=2.5):
    gain=scale/1.25
    at=(R*i/450+3.5)%R
    cx,cy,cz=[np.interp(at,r,q) for q in camera]
    eye=cz*gain+1.72
    y0=cy-5.55
    def coord(a,b):return (a+24)/.04,(b+19)/.04
    d=np.arange(-7,7,.008,dtype='f')
    m=np.arange(-7,7,.32,dtype='f')
    A,B=np.meshgrid(d,m)
    a=np.r_[A.ravel(),B.ravel()]+round(cx/.32)*.32
    b=np.r_[B.ravel(),A.ravel()]+round(cy/.32)*.32
    ok=(b>y0+1.4)&(abs(a-cx)<(b-y0+1.6)*.64)
    a,b=a[ok],b[ok]
    ij=coord(a,b)
    H=bil(grid['h'],*ij)
    L=bil(grid['light'],*ij)
    u,v,dep=project(a-cx,b-y0,gain*H-eye)
    w=L*np.clip((dep-1.75)/2.55,0,1)*np.clip((12-dep)/6.6,0,1)**1.6
    w*=.7+.3*np.clip((v-70)/160,0,1)
    w*=.82+.94*np.maximum(np.cos(a*78.53982)*np.cos(b*78.53982),0)**4
    # Fade multiply-overlaid distant surfaces behind near ridgelines
    col=np.clip((u*.5).astype('i'),0,159)
    depth=np.clip(((dep-1)*8).astype('i'),0,103)
    horizon=np.full((104,160),520,'f')
    np.minimum.at(horizon,(depth,col),v)
    horizon=np.minimum.accumulate(horizon,axis=0)
    w*=1-.67*np.clip((v-horizon[np.maximum(depth-5,0),col])/21,0,1)
    ok=(u>1)&(v>1)&(u<318)&(v<478)
    far=ramp((dep[ok]-5.1)/3.2)
    ix0=np.rint(u[ok]).astype(int)
    iy0=np.rint(v[ok]).astype(int)
    fog=np.bincount(iy0*320+ix0,weights=far*w[ok],minlength=480*320).reshape(480,320)
    # Diffusion only from distant surfaces; attenuate distant lines.
    cloud=blur(np.minimum(fog*175,255),5)
    mist=(cloud*.29+blur(cloud,13)*.66+blur(cloud,24)*.42)
    mist=56*(1-np.exp(-mist/49))*ramp((Y-80)/50)*ramp((160-abs(X-159.5))/35)
    w[ok]*=1-.42*far
    u,v,w=u[ok],v[ok],w[ok]
    ix,iy=u.astype('i'),v.astype('i')
    acc=0
    for di in [0,1]:
        for dj in [0,1]:
            acc=acc+np.bincount((iy+dj)*320+ix+di,weights=w*(1-abs(u-ix-di))*(1-abs(v-iy-dj)),minlength=480*320)
    raw=acc.reshape(480,320)
    l=170*(1-np.exp(-raw*.168))
    l=l*.5+blur(l,.76)*.75+blur(l,2.7)*.69+blur(l,6)*.36
    l*=np.clip((160-abs(X-159.5))/21,0,1)*np.clip((400-Y)/65,0,1)
    l*=np.clip((Y-80)/46,0,1)
    img=np.stack([np.interp(l,[0,25,85,155,255,450],a) for a in [[0,1,8,32,105,195],[0,23,91,169,233,255],[0,30,106,179,239,255]]],axis=-1)
    ds=np.linspace(at-3,at,200)%R
    a,b,h=[np.interp(ds,r,q) for q in (x,y,z)]
    u,v,_=project(a-cx,b-y0,gain*h+.045-eye)
    phase=i*2*np.pi/450
    storm=ramp((i-46)/123)*ramp((397-i)/131)
    haze=.67+.57*storm+.23*np.sin(X*.027+phase*3+Y*.009)
    img*=np.array([1,.88,.92])
    img+=(mist*haze)[:,:,None]*[.28,.75,.98]
    # Wind-blown showers. The far layer ends at the first ridge.
    A,B,C,F,G,J=seeds
    close=C>.61
    laps=np.rint(np.where(close,11+6*F,5+5*F))
    h=374
    yy=(h*(B+laps*i/450))%h+50
    gust=18*np.sin(2*phase)+5*np.sin(5*phase)
    xx=(A*420-(yy-215)*(.22+.09*J)+gust*(.65+C))%420-50
    slope=.22+.09*J-(36*np.cos(2*phase)+25*np.cos(5*phase))*(.65+C)*2*np.pi/(h*laps)
    tall=h*laps/450*.78+1.4
    wind=ramp((storm-.59*G)/.38)
    wind*=ramp((yy-93)/47)*ramp((378-yy)/68)*ramp((154-abs(xx-160))/35)
    wind*=.14+.86*ramp((np.hypot(xx-u[-1],yy-v[-1])-19)/37)
    ridge=np.min(horizon[-1].reshape(160,1),axis=1)
    below=ramp((yy-ridge[np.clip((xx/2).astype(int),0,159)]+10)/22)
    wind*=np.where(close,1-.15*below,1-.97*below)
    rain=Image.new('L',(960,1440))
    ink=ImageDraw.Draw(rain)
    for j in np.flatnonzero(wind>.02):
        x1,y1=xx[j]*3,yy[j]*3
        length=tall[j]*3
        amp=(123+89*J[j] if close[j] else 86+67*J[j])*wind[j]
        for t0,t1,alpha in [(1,.57,.31),(.57,.22,.72),(.22,0,1)]:
            ink.line((x1+t0*length*slope[j],y1-t0*length,x1+t1*length*slope[j],y1-t1*length),round(alpha*amp),3 if close[j] else 2)
    veil=np.asarray(rain.resize((320,480),Image.Resampling.LANCZOS),dtype='f')
    img+=(veil+.46*blur(veil,1.1))[:,:,None]*[.5,.86,1.]
    path=Image.new('L',(960,1440))
    pen=ImageDraw.Draw(path)
    for j in range(1,len(u)):
        t=j/(len(u)-1)
        pen.line((u[j-1]*3,v[j-1]*3,u[j]*3,v[j]*3),round(255*t**.68),round(3+5*t))
    tail=np.array(path.resize((320,480),Image.Resampling.LANCZOS))/255
    img+=tail[:,:,None]*[338,177,38]+(blur(tail*255,1.5)/255)[:,:,None]*[244,109,9]
    rad=(X+.5-u[-1])**2+(Y+.5-v[-1])**2
    for size,col in [(10,[61,39,7]),(4.8,[235,156,39]),(2.4,[314,257,118]),(1.65,[240,282,225])]:
        img+=np.exp(-rad/(2*size**2))[:,:,None]*col
    return Image.fromarray(np.clip(img,0,255).astype('uint8'))

def chunk(tag, data):
    return tag+struct.pack('<I',len(data))+data+bytes(len(data)%2)

def write_movie(path, frames):
    peak=max(map(len,frames))
    count=len(frames)
    header=struct.pack('<14I',66667,peak*15,0,16,count,0,1,peak,320,480,0,0,0,0)
    stream=struct.pack('<4s4sIHH8I4h',b'vids',b'MJPG',0,0,0,0,1,15,0,count,peak,0xffffffff,0,0,0,320,480)
    fmt=struct.pack('<IiiHH4sIiiII',40,320,480,1,24,b'MJPG',320*480*3,0,0,0,0)
    streams=chunk(b'LIST',b'strl'+chunk(b'strh',stream)+chunk(b'strf',fmt))
    head=chunk(b'LIST',b'hdrl'+chunk(b'avih',header)+streams)
    video=bytearray(b'movi')
    index=bytearray()
    for frame in frames:
        index.extend(struct.pack('<4sIII',b'00dc',16,len(video),len(frame)))
        video.extend(chunk(b'00dc',frame))
    path.write_bytes(chunk(b'RIFF',b'AVI '+head+chunk(b'LIST',video)+chunk(b'idx1',index)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpx',type=Path)
    parser.add_argument('--dem',type=Path)
    parser.add_argument('--height',type=float,default=2.5)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    parser.add_argument('--out',type=Path,default=Path('build'))
    args=parser.parse_args()
    if not 0.5 <= args.height <= 4:
        parser.error('Height must be 0.5 to 4.')
    prepare(args.gpx,args.dem)
    args.out.mkdir(exist_ok=True,parents=True)
    frames=[]
    for i in ([220] if args.preview else range(450)):
        image=render(i,args.height)
        if args.mirror:
            image=image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if i==220:
            image.save(args.out/'preview.png')
        if not args.preview:
            buffer=io.BytesIO()
            image.save(buffer,'JPEG',quality=82,subsampling=2,progressive=False)
            frames.append(buffer.getvalue())
            if i%30==0:
                print(f'{i}/450',flush=True)
    if frames:
        write_movie(args.out/'RAIN.AVI',frames)

if __name__=='__main__':
    main()
