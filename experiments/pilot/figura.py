"""Gráfico opcional. Requiere matplotlib."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

root=Path(__file__).parent
with (root/'datos'/'ejemplo.csv').open() as f:
    rows=list(csv.DictReader(f))
fig,axs=plt.subplots(1,3,figsize=(12,4.7))
fig.subplots_adjust(left=.05,right=.98,top=.75,bottom=.22,wspace=.10)
fig.text(.05,.89,"Un fotograma cambia qué planes funcionan",size=19,weight='bold',color='#192C3D')
fig.text(.05,.822,"Posición de los pies antes de cada paso del simulador. Los puntos grandes indican cuándo se pulsa el dash diagonal.",size=10,color='#344E61')
cases=[(94568,0,'A   Plan inicial','Salto 10  ·  Dash 34','#00756D'),(94568,1,'B   Mismo dash','Salto 11  ·  Dash 34','#B44224'),(94546,1,'C   Corrección','Salto 11  ·  Dash 12','#00756D')]
for ax,(pid,delay,name,info,color) in zip(axs,cases):
    seq=[r for r in rows if int(r['id'])==pid and int(r['delay'])==delay]
    assert seq[-1]['terminal']=='1'
    x=[int(r['x'])+4 for r in seq]
    y=[int(r['y'])+8 for r in seq]
    idx=next(i for i,r in enumerate(seq) if r['buttons']=='38')
    for l,t,w in [(0,88,40),(80,64,16)]:
        ax.add_patch(Rectangle((l,t),w,110-t,color='#D0D9DF',lw=0))
    ax.plot(x,y,'o-',markersize=2.4,color=color,lw=1.4)
    ax.scatter(x[idx],y[idx],s=64,color=color,edgecolor='white',zorder=3)
    ax.set_xlim(0,128)
    ax.set_ylim(100,16)
    ax.set_aspect('equal')
    ax.set_xticks([0,40,80,120])
    ax.set_yticks([24,48,64,88])
    ax.tick_params(length=0,colors='#546F80',labelsize=8)
    if delay: ax.tick_params(labelleft=False)
    ax.set_facecolor('#F5F7F9')
    for s in ax.spines.values():s.set_visible(False)
    ax.set_title(name,loc='left',size=12,color='#192C3D',weight='bold',pad=10)
    ax.text(0,-.22,info,transform=ax.transAxes,size=10,color='#192C3D')
    ax.text(1,-.22,'Llega' if seq[-1]['reward']=='1' else 'Falla',transform=ax.transAxes,size=10,color=color,weight='bold',ha='right')
fig.text(.05,.052,"Cppleste   /   Hueco de 5 bloques, destino de 2 bloques situado 3 más arriba. Coordenadas en píxeles, eje vertical creciente hacia abajo.",fontsize=9,color='#546F80')
fig.savefig(root.parent.parent/'assets'/'pilot-trajectories.png',dpi=150)
