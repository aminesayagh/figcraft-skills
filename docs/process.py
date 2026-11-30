#!/usr/bin/env python3
"""Draws the treasure map of the process as an Excalidraw file.  process.py OUT.excalidraw

See process-map.md. The random seed is fixed: the same script gives the same map.
"""
import sys
import json,random,math
random.seed(11); E=[]
INK="#4a2f1b"; SAND="#f7e6bd"
def el(t,x,y,w,h,**k):
    e=dict(id=f"{t}{len(E)}",type=t,x=x,y=y,width=w,height=h,angle=0,strokeColor=INK,backgroundColor="transparent",fillStyle="solid",strokeWidth=2,strokeStyle="solid",
      roughness=1,opacity=100,groupIds=[],frameId=None,roundness=None,seed=random.randrange(1<<30),version=1,versionNonce=random.randrange(1<<30),isDeleted=False,
      boundElements=None,updated=1796000000000,link=None,locked=False,index=f"a{len(E):04d}"); e.update(k); E.append(e); return e
def oval(cx,cy,w,h,fill="transparent",**k): return el("ellipse",cx-w/2,cy-h/2,w,h,backgroundColor=fill,**k)
def rect(x,y,w,h,fill="transparent",r=True,**k): return el("rectangle",x,y,w,h,backgroundColor=fill,roundness={"type":3} if r else None,**k)
def line(p,fill="transparent",smooth=False,close=False,**k):
    if close: p=p+[p[0]]
    x,y=p[0]; q=[[a-x,b-y] for a,b in p]
    return el("line",x,y,max(a for a,_ in q)-min(a for a,_ in q),max(b for _,b in q)-min(b for _,b in q),points=q,lastCommittedPoint=None,startBinding=None,endBinding=None,startArrowhead=None,endArrowhead=None,backgroundColor=fill,roundness={"type":2} if smooth else None,**k)
def text(x,y,s,size,color=INK,align="left",font=5):
    w=max(map(len,s.split("\n")))*size*.55
    if align=="right": x-=w
    if align=="center": x-=w/2
    el("text",x,y,w,len(s.split("\n"))*size*1.25,text=s,originalText=s,fontSize=size,fontFamily=font,textAlign=align,verticalAlign="top",containerId=None,lineHeight=1.25,autoResize=True,strokeColor=color)
thin=dict(strokeWidth=1)
# ---- paper
W,H,ROW,Y0=1400,2060,196,330
edge=[(40+random.randint(-14,14),y) for y in range(60,H-40,120)]+[(x,H-40+random.randint(-14,14)) for x in range(60,W-40,120)]
edge+=[(W-40+random.randint(-14,14),y) for y in range(H-50,50,-120)]+[(x,40+random.randint(-14,14)) for x in range(W-60,60,-120)]
line(edge,SAND,True,True,strokeWidth=4,strokeColor="#8a5a2b",roughness=2)
# ---- decor
def wave(x,y,c="#4a9bb5"):
    for dx,dy in ((0,0),(30,20)): line([(x+dx+i*14,y+dy+(-7 if i%2 else 5)) for i in range(6)],smooth=True,strokeColor=c)
def mountain(x,y):
    for dx,h,f in ((70,70,"#c9b79c"),(0,100,"#b5a084")):
        line([(x+dx-60,y),(x+dx,y-h),(x+dx+60,y)],f,False,True)
        line([(x+dx-18,y-h*.7),(x+dx,y-h),(x+dx+18,y-h*.7),(x+dx+6,y-h*.62),(x+dx-6,y-h*.7)],"#ffffff",False,True,**thin)
def pine(x,y):
    rect(x-5,y-16,10,18,"#8a5a2b",False,**thin)
    for k in (0,22,42): line([(x-30+k*.35,y-14-k),(x,y-58-k),(x+30-k*.35,y-14-k)],"#6a994e",False,True,**thin)
def palm(x,y):
    line([(x-4,y),(x+6,y-45),(x+20,y-85),(x+28,y-82),(x+16,y-42),(x+8,y)],"#a47148",True,True,**thin)
    for a,b in ((-50,-5),(-38,-32),(50,-28),(58,2),(15,-42)): line([(x+24,y-84),(x+24+a*.6,y-84+b*.9-10),(x+24+a,y-84+b+14),(x+24+a*.5,y-84+b*.6+4)],"#52a65a",True,True,**thin)
def cactus(x,y):
    rect(x-10,y-80,22,80,"#6a994e"); line([(x+12,y-30),(x+36,y-30),(x+36,y-56)],strokeWidth=10,strokeColor="#6a994e",smooth=False); line([(x-10,y-42),(x-32,y-42),(x-32,y-64)],strokeWidth=10,strokeColor="#6a994e")
def serpent(x,y):
    for i,s in enumerate((1,.8,.6)): line([(x+i*62,y),(x+i*62+10*s,y-46*s),(x+i*62+44*s,y-46*s),(x+i*62+54*s,y),(x+i*62+38*s,y),(x+i*62+27*s,y-22*s),(x+i*62+16*s,y)],"#7bb8a4",True,True)
    line([(x-18,y),(x-28,y-60),(x-50,y-66),(x-56,y-84),(x-30,y-98),(x-8,y-84),(x-2,y)],"#7bb8a4",True,True); oval(x-32,y-82,8,8,INK)
    wave(x-60,y+12); wave(x+60,y+14)
def skull(x,y):
    oval(x,y,62,56,"#fffaf0"); rect(x-17,y+18,34,22,"#fffaf0")
    oval(x-13,y,16,18,INK); oval(x+13,y,16,18,INK); line([(x-5,y+31),(x-5,y+39)],**thin); line([(x+5,y+31),(x+5,y+39)],**thin)
    for s in (-1,1): line([(x-46*s,y+26),(x+46*s,y+60)],strokeWidth=4)
def boat(x,y):
    line([(x-74,y),(x+74,y),(x+48,y+42),(x-50,y+42)],"#a0622d",False,True)
    line([(x,y),(x,y-110)],strokeWidth=4); line([(x+4,y-104),(x+66,y-52),(x+4,y-18)],"#fffaf0",True,True); line([(x-4,y-96),(x-50,y-50),(x-4,y-18)],"#e63946",True,True)
    line([(x,y-112),(x+30,y-122),(x,y-132)],"#e63946",False,True); wave(x-90,y+50); wave(x+10,y+54)
def compass(x,y,r=62):
    oval(x,y,2*r,2*r,"#fffaf0"); 
    for a in range(4):
        t=a*math.pi/2; c=lambda d,ang:(x+d*math.sin(ang),y-d*math.cos(ang))
        line([c(r+14,t),c(16,t+math.pi/4),(x,y),c(16,t-math.pi/4)],"#e63946" if a==0 else "#8a5a2b",False,True,**thin)
    text(x,y-r-46,"N",24,align="center")
# ---- path
xs=[1050]+[300 if i%2==0 else 1050 for i in range(7)]+[1050]
P=[(x,Y0+i*ROW) for i,x in enumerate(xs)]
pts=[]
for (a,b),(c,d) in zip(P,P[1:]):
    s=1 if c>a else -1
    pts+=[(a,b),(a+s*50,b+ROW*.40),(a+s*190,b+ROW*.5),((a+c)/2,b+ROW*.5+random.choice((-9,9))),(c-s*190,b+ROW*.5),(c-s*50,b+ROW*.60)]
pts.append(P[-1])
line(pts,smooth=True,strokeWidth=6,strokeStyle="dashed",strokeColor="#c0392b",roughness=1)
# ---- helpers: one small creature, with its own color and tool
def pencil(x,y):
    line([(x-10,y+34),(x+28,y-30),(x+42,y-22),(x+4,y+42)],"#ffd166",False,True); line([(x-10,y+34),(x+4,y+42),(x-12,y+50)],INK,False,True)
def palette(x,y):
    oval(x+14,y+4,64,50,"#e7c49a")
    for a,b,c in ((-4,0,"#e63946"),(12,-9,"#ffd166"),(30,-4,"#4a9bb5"),(10,13,"#6a994e")): oval(x+a,y+4+b,13,13,c,**thin)
def screens(x,y):
    rect(x-8,y-22,58,40,"#fffaf0"); line([(x+20,y+18),(x+20,y+28)]); line([(x+6,y+29),(x+36,y+29)]); rect(x+38,y-4,22,38,"#bde0fe")
def puzzle(x,y):
    rect(x-6,y-20,32,32,"#ffd166",False); rect(x+26,y-20,32,32,"#4a9bb5",False); rect(x-6,y+12,32,32,"#e63946",False); oval(x+27,y-4,14,14,"#ffd166",**thin); oval(x+10,y+12,14,14,"#e63946",**thin)
def glass(x,y):
    line([(x+6,y+24),(x-10,y+46)],strokeWidth=8,strokeColor="#8a5a2b"); oval(x+22,y,50,50,"#dff3fa",strokeWidth=4)
def boxes(x,y):
    rect(x-6,y+14,34,30,"#c98b4b",False); rect(x+30,y+14,34,30,"#e0a860",False); rect(x+12,y-18,34,30,"#c98b4b",False)
    for a,b in ((11,14),(47,14),(29,-18)): line([(x+a,y+b),(x+a,y+b+12)],strokeWidth=4,strokeColor="#fffaf0")
def parcel(x,y):
    rect(x-6,y-8,62,50,"#c98b4b",False); line([(x+25,y-8),(x+25,y+42)],strokeWidth=4,strokeColor="#e63946"); line([(x-6,y+16),(x+56,y+16)],strokeWidth=4,strokeColor="#e63946"); line([(x+25,y-8),(x+10,y-24),(x+25,y-8),(x+40,y-24),(x+25,y-8)],strokeWidth=3,strokeColor="#e63946")
def helper(x,y,color,tool,i):
    oval(x,y+46,200,66,"#e9cf93",strokeColor="#b08a4f"); 
    bx=x-28
    oval(bx-17,y+46,24,14,color); oval(bx+17,y+46,24,14,color)
    oval(bx,y,86,94,color)
    line([(bx-42,y-22),(bx-30,y-46),(bx,y-56),(bx+30,y-46),(bx+42,y-22),(bx,y-30)],"#e63946" if color!="#ff9b9b" else "#4a9bb5",True,True)
    line([(bx-42,y-24),(bx-62,y-34),(bx-58,y-14)],"#e63946" if color!="#ff9b9b" else "#4a9bb5",False,True)
    for d in (-15,15): oval(bx+d,y-6,22,24,"#ffffff",**thin); oval(bx+d+3,y-4,9,11,INK,**thin)
    line([(bx-13,y+16),(bx,y+25),(bx+14,y+15)],smooth=True)
    tool(x+30,y)
    oval(x-98,y-40,46,46,"#fffaf0"); text(x-98,y-56,str(i),26,align="center")
S=[("Draw","Turn the idea into screens","figcraft","#ffd166",pencil,0),
("Variables","Name the colors, texts and spaces","figcraft-design-variables","#a8dadc",palette,0),
("Responsive","Make it fit every screen","figcraft-responsive","#ff9b9b",screens,1),
("Components","Find the parts to use again","figcraft-component-proposal","#cdb4db",puzzle,1),
("Consistency","Hunt every little difference","figcraft-design-consistency","#b7e4c7",glass,0),
("Organize","Put everything in its place","figcraft-layers-organization","#ffc9a0",boxes,0),
("Handoff","Pack it all for the developer","figcraft-developer-handoff","#bde0fe",parcel,1)]
decor=[lambda x,y:(palm(x,y+40),palm(x+70,y+55)),lambda x,y:mountain(x-30,y+50),lambda x,y:(pine(x-50,y+45),pine(x+10,y+55),pine(x+65,y+42)),lambda x,y:serpent(x-10,y+30),lambda x,y:(cactus(x,y+50),cactus(x+90,y+40)),lambda x,y:skull(x+10,y-20),lambda x,y:(pine(x-40,y+10),pine(x+30,y+18))]
for i,((t,w,sk,c,tool,demo),(x,y)) in enumerate(zip(S,P[1:])):
    left=x<700; helper(x,y,c,tool,i+1)
    a="left"; tx=x+130 if left else 535
    text(tx,y-58,t,38,align=a); text(tx,y-8,w,23,"#6b4a2f",a); text(tx,y+26,sk+("  (demo)" if demo else ""),20,"#b3261e",a)
    decor[i](1080 if left else 230,y)
# ---- title, start, treasure
text(130,96,"The Design Treasure Map",58); text(134,178,"Seven stops, and a helper at each one",26,"#6b4a2f")
compass(1200,150,44)
boat(*[P[0][0],P[0][1]-10]); text(690,P[0][1]-20,"Start: your idea",28); wave(250,P[0][1]); wave(400,P[0][1]-20); wave(530,P[0][1]+10)
x,y=P[-1]
oval(x,y+64,340,90,"#e9cf93",strokeColor="#b08a4f")
for a in range(-30,61,30):
    t=math.radians(a); line([(x+105*math.sin(t),y-30-105*math.cos(t)),(x+145*math.sin(t),y-30-145*math.cos(t))],strokeWidth=4,strokeColor="#f4a300")
line([(x-88,y-8),(x-94,y-60),(x-50,y-84),(x+50,y-84),(x+94,y-60),(x+88,y-8)],"#8a5a2b",True,True)
for a,b in ((-60,-8),(-34,-20),(-8,-12),(18,-24),(44,-10),(64,-4),(-20,-30),(32,-30)): oval(x+a,y+b,34,30,"#ffd23f")
line([(x-30,y-44),(x-14,y-56),(x+2,y-44),(x-14,y-26)],"#5bc0eb",False,True)
rect(x-92,y,184,74,"#a0622d",False,strokeWidth=3)
for a in (-62,46): rect(x+a,y,16,74,"#ffd23f",False,**thin)
rect(x-16,y+10,32,36,"#ffd23f"); oval(x,y+26,9,11,INK)
text(535,y-24,"The treasure",46); text(535,y+40,"A design ready to be built",26,"#6b4a2f")
palm(200,y+70); palm(290,y+84)
json.dump(dict(type="excalidraw",version=2,source="local",elements=E,appState={"viewBackgroundColor":"#5a3d28"},files={}),open(sys.argv[1],"w"))
