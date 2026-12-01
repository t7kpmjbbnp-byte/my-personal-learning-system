#!/usr/bin/env python3
"""Generate deterministic synthetic diagram fixtures; never reads external data."""
from __future__ import annotations
import argparse, hashlib, json, math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H, SEED = 960, 640, 20261201
CENTERS = ((210, 220), (480, 420), (750, 220))
LABELS = ("DIEM A", "DIEM B", "DIEM C")
RADIUS = 72
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""): h.update(block)
    return h.hexdigest()

def base_diagram(kind="positive"):
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    nodes = []
    if kind == "blank":
        d.text((40, 40), "NO TARGET NODES", fill="black", font=ImageFont.truetype(FONT, 28))
        return im, nodes
    if kind == "distractor-circles":
        for x, y in CENTERS: d.ellipse((x-RADIUS,y-RADIUS,x+RADIUS,y+RADIUS), outline="black", width=5)
        d.text((40, 40), "UNLABELLED CIRCLES", fill="black", font=ImageFont.truetype(FONT, 28))
        return im, nodes
    d.line((282,240,408,400), fill="black", width=5)
    d.line((552,400,678,240), fill="black", width=5)
    f = ImageFont.truetype(FONT, 25)
    for label, (x,y) in zip(LABELS, CENTERS):
        d.ellipse((x-RADIUS,y-RADIUS,x+RADIUS,y+RADIUS), outline="black", width=5)
        b=d.textbbox((0,0),label,font=f)
        d.text((x-(b[2]-b[0])/2,y-(b[3]-b[1])/2),label,fill="black",font=f)
        nodes.append({"label":label,"center":[x,y],"radius":RADIUS})
    return im,nodes

def transform(im,nodes,variant):
    ns=[dict(n) for n in nodes]
    if variant=="tilt-3deg":
        im=im.rotate(3,resample=Image.Resampling.BICUBIC,expand=False,fillcolor="white")
        a=math.radians(3)
        for n in ns:
            x,y=n["center"]; dx,dy=x-W/2,y-H/2
            n["center"]=[round(W/2+dx*math.cos(a)+dy*math.sin(a)),round(H/2-dx*math.sin(a)+dy*math.cos(a))]
    elif variant=="gaussian-noise":
        rng=random.Random(SEED); px=im.load()
        for y in range(H):
            for x in range(W):
                z=round(rng.gauss(0,12)); px[x,y]=tuple(max(0,min(255,c+z)) for c in px[x,y])
    elif variant=="low-contrast": im=ImageEnhance.Contrast(im).enhance(.45)
    elif variant in ("scale-65pct","scale-140pct"):
        s=.65 if variant=="scale-65pct" else 1.4
        small=im.resize((round(W*s),round(H*s)),Image.Resampling.LANCZOS)
        out=Image.new("RGB",(W,H),"white"); left=(W-small.width)//2; top=(H-small.height)//2
        out.paste(small,(left,top)); im=out
        for n in ns:
            x,y=n["center"]; n["center"]=[round(left+x*s),round(top+y*s)]; n["radius"]=round(n["radius"]*s)
    return im,ns

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("--out",type=Path,required=True); args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True); cases=[]
    for v in ("clean","tilt-3deg","gaussian-noise","low-contrast","scale-65pct","scale-140pct"):
        im,nodes=transform(*base_diagram(),v); name=v+".png"; p=args.out/name; im.save(p,format="PNG",optimize=False)
        cases.append({"id":v,"file":name,"kind":"positive","expectedNodeCount":3,"nodes":nodes,"sha256":sha(p)})
    for v in ("blank","distractor-circles"):
        im,nodes=base_diagram(v); name="negative-"+v+".png"; p=args.out/name; im.save(p,format="PNG",optimize=False)
        cases.append({"id":"negative-"+v,"file":name,"kind":"negative","expectedNodeCount":0,"nodes":nodes,"sha256":sha(p)})
    manifest={"schemaVersion":1,"syntheticOnly":True,"seed":SEED,"imageSize":[W,H],"labelLanguage":"ASCII English; geometry fixture only","cases":cases}
    mp=args.out/"manifest.json"; mp.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    assert len([c for c in cases if c["kind"]=="positive"])==6
    assert len([c for c in cases if c["kind"]=="negative"])==2
    assert all(sha(args.out/c["file"])==c["sha256"] for c in cases)
    print(json.dumps({"status":"PASS","syntheticOnly":True,"cases":8,"positive":6,"negative":2,"manifestSha256":sha(mp),"fixtureHashesVerified":True},indent=2))
if __name__=="__main__": main()
