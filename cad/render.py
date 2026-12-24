import numpy as np, matplotlib, sys
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

def load(p):
    d=open(p,'rb').read()
    n=int.from_bytes(d[80:84],'little')
    a=np.frombuffer(d[84:84+n*50],dtype=np.uint8).reshape(n,50)
    return a[:,12:48].copy().view(np.float32).reshape(n,3,3)

def render(stl,out,elev=32,azim=-58,title=''):
    t=load(stl)
    ctr=t.mean(axis=1)
    e=np.radians(elev); a=np.radians(azim)
    cam=np.array([np.cos(e)*np.cos(a), np.cos(e)*np.sin(a), np.sin(e)])
    order=np.argsort(ctr@cam)
    t=t[order]
    n=np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
    ln=np.linalg.norm(n,axis=1); ln[ln==0]=1; n=n/ln[:,None]
    light=np.array([0.3,0.45,0.84]); light/=np.linalg.norm(light)
    sh=np.clip(np.abs(n@light),0.18,1.0)*0.75+0.22
    base=np.array([0.36,0.56,0.98])
    cols=np.clip(base[None,:]*sh[:,None],0,1)
    fig=plt.figure(figsize=(10,7.5)); ax=fig.add_subplot(111,projection='3d')
    ax.add_collection3d(Poly3DCollection(t,facecolors=cols,edgecolors='none'))
    mn=t.reshape(-1,3).min(0); mx=t.reshape(-1,3).max(0); c=(mn+mx)/2; r=(mx-mn).max()/2*1.02
    ax.set_xlim(c[0]-r,c[0]+r); ax.set_ylim(c[1]-r,c[1]+r); ax.set_zlim(c[2]-r,c[2]+r)
    ax.set_box_aspect((1,1,1)); ax.view_init(elev=elev,azim=azim); ax.set_axis_off()
    if title: ax.set_title(title,fontsize=13,color='#14407a',weight='bold',y=0.93)
    plt.tight_layout(); plt.savefig(out,dpi=135,facecolor='white'); plt.close()
    print('ok',out)

if __name__=='__main__':
    render(sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]),
           sys.argv[5] if len(sys.argv)>5 else '')
