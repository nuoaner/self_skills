#!/usr/bin/env python3
"""Local static-motion and registered-frame sticker exporter."""
import argparse, json, math, os, re, shutil, subprocess, tempfile, unicodedata, zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageSequence

SIZE=320
MARGIN=16
TICK=20
ART=(MARGIN,MARGIN,SIZE-MARGIN,246)
KEY=255
def require(condition, message):
    if not condition:
        raise ValueError(message)

def asset(root, path):
    p=(root / path).resolve()
    require(p.is_relative_to(root) and p.is_file(), f"Invalid asset: {path}")
    return p

def load(root, spec):
    with Image.open(asset(root,spec['file'])) as src:
        require(src.format=='PNG' and getattr(src,'n_frames',1)==1,'Use static PNG source frames')
        im=src.convert('RGBA')
    require(im.getchannel('A').getextrema()[0]==0,'Source needs a transparent background; key out flat backgrounds first')
    if 'crop' in spec:
        box=spec['crop']
        require(len(box)==4 and all(type(n) is int for n in box) and
                0<=box[0]<box[2]<=im.width and 0<=box[1]<box[3]<=im.height, 'Invalid crop')
        im=im.crop(box)
        edge=im.getchannel('A').getbbox()
        require(edge is not None and edge[0]>0 and edge[1]>0 and
                edge[2]<im.width and edge[3]<im.height,'Crop is empty or foreground touches the crop boundary')
    return im

def gif_frames(frames):
    # Use a common palette for a stable look, keeping one index for binary GIF transparency.
    tiles=Image.new('RGB',(80*len(frames),80))
    for i,f in enumerate(frames):
        tiles.paste(f.resize((80,80),Image.Resampling.NEAREST).convert('RGB'),(80*i,0))
    palette=tiles.quantize(colors=255)
    # The unused 256th palette entry can still be selected by quantize; remap it to its nearest usable color.
    colors=palette.getpalette()
    require(colors is not None and len(colors)>=3,'Invalid palette')
    colors=(colors+colors[:3]*256)[:768]
    colors[765:768]=colors[:3]
    palette.putpalette(colors)
    result=[]
    for f in frames:
        p=f.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE)
        p=p.point(list(range(255))+[0]); p.putpalette(colors)
        p.paste(KEY,mask=f.getchannel('A').point(lambda a:255 if a<128 else 0))
        result.append(p)
    return result

def compose(root, item, font):
    caption=item['caption'].strip()
    mode=item['mode']
    specs=item['frames']
    require(mode in ('accent','frames'),f"Invalid mode: {mode}")
    require(1<=len(specs)<=24,'Use 1–24 source frames')
    images=[load(root,s) for s in specs]
    if mode=='accent':
        require(len(images)==1,'Accent requires one still')
        d=item.get('duration_ms',2000)
        require(type(d) is int and 400<=d<=8000 and d%200==0,'Accent duration must be 400–8000 ms, divisible by 200')
        motion=item.get('motion','bounce')
        require(motion in ('bounce','float','sway'),'Accent motion must be bounce, float or sway')
        def offset(i):
            phase=2*math.pi*i/10
            if motion=='sway':return (round(8*math.sin(phase)),0)
            if motion=='float':return (0,round(6*math.sin(phase)))
            return (0,-round(9*math.sin(phase/2)**2))
        shifts=[offset(i) for i in range(10)]
        images=images*10
        durations=[d//10]*10
    else:
        require(len(images)>=3,'Frame motion requires at least 3 source frames')
        durations=[s['duration_ms'] for s in specs]
        shifts=[(0,0)]*len(images)
    require(all(type(t) is int and 40<=t<=2000 and t%TICK==0 for t in durations)
            and 400<=sum(durations)<=8000,'Invalid frame timing (40–2000 ms, multiple of 20; total 400–8000 ms)')
    require(len({im.size for im in images})==1,'Register source frames on the same canvas first')
    boxes=[im.getchannel('A').getbbox() for im in images]
    require(all(b is not None for b in boxes),'Blank source frame')
    if mode=='frames':
        require(len({im.tobytes() for im in images})>=3,'Frame motion needs at least 3 distinct poses')
    left=min(b[0] for b in boxes); top=min(b[1] for b in boxes)
    right=max(b[2] for b in boxes); bottom=max(b[3] for b in boxes)
    aw=right-left; ah=bottom-top
    factor=min((ART[2]-ART[0]-22)/aw,(ART[3]-ART[1]-24)/ah)
    if item.get('pixel_art',True) and factor>=1: factor=max(1,math.floor(factor))
    dims=(max(1,round(aw*factor)),max(1,round(ah*factor)))
    base=((SIZE-dims[0])//2,(ART[1]+ART[3]-dims[1])//2)
    frames=[]
    for im,shift in zip(images,shifts):
        out=Image.new('RGBA',(SIZE,SIZE))
        out.alpha_composite(im.crop((left,top,right,bottom)).resize(
            dims,Image.Resampling.NEAREST if item.get('pixel_art',True) else Image.Resampling.LANCZOS),
            (base[0]+shift[0],base[1]+shift[1]))
        draw=ImageDraw.Draw(out)
        box=draw.textbbox((0,0),caption,font=font,stroke_width=2)
        width=box[2]-box[0]; height=box[3]-box[1]
        require(width<=SIZE-2*MARGIN and height<=46,'Caption too large; shorten it or supply a smaller font')
        draw.text(((SIZE-width)//2-box[0],274-height//2-box[1]),caption,font=font,
                  fill='white',stroke_width=2,stroke_fill='#222222')
        frames.append(out)
    return frames,durations

def check_gif(path,total,mode):
    fingerprints=set(); elapsed=0; count=0
    with Image.open(path) as gif:
        require(gif.size==(SIZE,SIZE) and gif.info.get('loop')==0,'GIF size or loop flag invalid')
        for frame in ImageSequence.Iterator(gif):
            rgba=frame.convert('RGBA'); a=rgba.getchannel('A'); box=a.getbbox()
            require(a.getextrema()==(0,255) and box and box[0]>=MARGIN and
                    box[1]>=MARGIN and box[2]<=SIZE-MARGIN and box[3]<=SIZE-MARGIN,'Missing alpha or unsafe margins')
            elapsed+=frame.info.get('duration',0); count+=1
            fingerprints.add(rgba.crop((0,0,SIZE,250)).tobytes())
    require(len(fingerprints)>=(3 if mode=='frames' else 2) and elapsed==total,'No decoded pose changes or incorrect timing')
    return {'decoded_frames':count,'duration_ms':elapsed,'distinct_art_frames':len(fingerprints)}

def preview(gifs, dest):
    require(shutil.which('ffmpeg') is not None and shutil.which('ffprobe') is not None,'FFmpeg and ffprobe are required')
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','320x320',
                           '-framerate','50','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],
                          stdin=subprocess.PIPE)
    emitted=0
    try:
        for path in gifs:
            with Image.open(path) as gif:
                for f in ImageSequence.Iterator(gif):
                    bg=Image.new('RGBA',(SIZE,SIZE),'#e7ecf3');bg.alpha_composite(f.convert('RGBA'))
                    ticks=f.info['duration']//TICK
                    proc.stdin.write(bg.convert('RGB').tobytes()*ticks);emitted+=ticks
    finally:
        proc.stdin.close(); rc=proc.wait()
    require(rc==0 and emitted>0,'Preview encode failed')
    probe=subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries',
                                   'stream=nb_read_frames','-of','csv=p=0',str(dest)],text=True)
    require(probe.strip()==str(emitted),'Preview decode did not match exported GIF timing')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest',type=Path);ap.add_argument('--out',type=Path)
    ap.add_argument('--check-only',action='store_true',help='Validate input and render frames in memory, without writing outputs')
    ap.add_argument('--font',type=Path,required=True,help='Font file covering the captions')
    args=ap.parse_args()
    if args.check_only == (args.out is not None):
        ap.error('choose exactly one of --check-only or --out')
    if args.out is not None:
        require(not args.out.exists(),'Output exists; use a fresh directory')
    manifest=args.manifest.resolve()
    doc=json.loads(manifest.read_text(encoding='utf-8'))
    require(doc['version']==2,'Expected manifest version 2')
    entries=doc['stickers']; require(1<=len(entries)<=100 and len(entries)==doc['expected_count'],'Sticker count does not match expected_count')
    ids=[e['id'] for e in entries]; captions=[unicodedata.normalize('NFKC',e['caption']).strip() for e in entries]
    require(len(set(ids))==len(ids) and all(re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,45}',x) for x in ids),'Use unique safe sticker IDs')
    require(len(set(captions))==len(captions) and all(c and '\n' not in c and '\r' not in c for c in captions),'Use unique, nonempty one-line captions')
    font=ImageFont.truetype(str(args.font),28)
    if args.check_only:
        for item in entries:
            try:
                _, durations=compose(manifest.parent,item,font)
            except (KeyError,TypeError,ValueError,OSError) as e:
                raise ValueError(f"{item['id']}: {e}") from e
            print(f"{item['id']}: {item['mode']}, {sum(durations)} ms")
        print(f"Input preflight passed for {len(entries)} stickers; GIF/MP4 not exported or tested.")
        return
    require(all(shutil.which(tool) for tool in ('ffmpeg','ffprobe')), 'FFmpeg and ffprobe are required')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.sticker-',dir=args.out.parent) as staging:
        build=Path(staging)/'build';build.mkdir()
        gifs=[];records=[]
        for item in entries:
            frames,durations=compose(manifest.parent,item,font)
            g=gif_frames(frames);path=build/(item['id']+'.gif')
            g[0].save(path,save_all=True,append_images=g[1:],duration=durations,
                      loop=0,transparency=KEY,disposal=2,optimize=False)
            gifs.append(path)
            records.append({'id':item['id'],'mode':item['mode'],'caption':item['caption'],**check_gif(path,sum(durations),item['mode'])})
        preview(gifs,build/'preview.mp4')
        zpath=build/'stickers.zip'
        with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
            for g in gifs:z.write(g,g.name)
        with zipfile.ZipFile(zpath) as z: require(z.testzip() is None and z.namelist()==[g.name for g in gifs],'ZIP verification failed')
        (build/'qa.json').write_text(json.dumps({'stickers':records,'visual_review':'required'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        os.rename(build,args.out)
    print(f'Exported and decoded {len(entries)} GIFs plus MP4; visual review still required.')

if __name__=='__main__':
    try:main()
    except (KeyError,TypeError,ValueError,OSError,subprocess.SubprocessError) as e: raise SystemExit(str(e)) from None
