import os, re, sys, json, subprocess, asyncio, textwrap, urllib.request
VOICE='ko-KR-SunHiNeural'; RATE='+10%'
import edge_tts
def dur(p):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p]).decode().strip())
def run(*a):
    subprocess.run(list(a),check=True)
urls=json.load(open('wife_urls.json'))
lines=[l.strip() for l in open('wife_narr.txt',encoding='utf-8') if l.strip()]
N=len(lines); assert N==len(urls)==4,(N,len(urls))
os.makedirs('w/out',exist_ok=True); os.chdir('w')
async def tts(t,fn):
    await edge_tts.Communicate(t,VOICE,rate=RATE,pitch='+4Hz').save(fn)
C=[];NR=[]
for i in range(N):
    p='%02d'%(i+1)
    urllib.request.urlretrieve(urls[i],'c%s.mp4'%p)
    asyncio.run(tts(lines[i],'n%s.mp3'%p))
    C.append(dur('c%s.mp4'%p)); NR.append(dur('n%s.mp3'%p))
print('clips',C,'narr',NR)
segs=[];S=[];t=0.0
for i in range(N):
    p='%02d'%(i+1)
    pad=max(0.0,NR[i]+1.0-C[i])
    vf='scale=-2:1280,crop=720:1280,setsar=1,fps=30,format=yuv420p'
    if pad>0: vf+=',tpad=stop_mode=clone:stop_duration=%.2f'%pad
    fc='[0:v]%s[v];[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.3[m];[1:a]aresample=44100,aformat=channel_layouts=stereo,adelay=500|500[n];[m][n]amix=inputs=2:normalize=0:duration=longest[a]'%vf
    run('ffmpeg','-y','-loglevel','error','-i','c%s.mp4'%p,'-i','n%s.mp3'%p,'-filter_complex',fc,'-map','[v]','-map','[a]','-t','%.2f'%(C[i]+pad),'-c:v','libx264','-preset','veryfast','-crf','21','-c:a','aac','-b:a','128k','seg%s.mp4'%p)
    S.append(t); t+=C[i]+pad; segs.append("file 'seg%s.mp4'"%p)
open('list.txt','w').write('\n'.join(segs)+'\n')
cues=[]
for i in range(N):
    sents=[s for s in re.split(r'(?<=[.!?])\s+',lines[i]) if s]
    tot=sum(len(s) for s in sents); a=S[i]+0.6; b=S[i]+0.5+NR[i]; acc=0
    for s in sents:
        st=a+(b-a)*acc/tot; acc+=len(s); cues.append((st,a+(b-a)*acc/tot,textwrap.wrap(s,width=13)))
def ass(x):
    cs=int(round(x*100)); return '%d:%02d:%02d.%02d'%(cs//360000,(cs//6000)%60,(cs//100)%60,cs%100)
def srt(x):
    ms=int(round(x*1000)); return '%02d:%02d:%02d,%03d'%(ms//3600000,(ms//60000)%60,(ms//1000)%60,ms%1000)
H='''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,NanumGothic,46,&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,6,0,2,40,40,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
with open('sub.ass','w',encoding='utf-8') as f:
    f.write(H)
    for s,e,l in cues: f.write('Dialogue: 0,%s,%s,Default,,0,0,0,,%s\n'%(ass(s),ass(e),'\\N'.join(l)))
with open('out/wife_ep1_ko.srt','w',encoding='utf-8') as f:
    for k,(s,e,l) in enumerate(cues,1): f.write('%d\n%s --> %s\n%s\n\n'%(k,srt(s),srt(e),'\n'.join(l)))
run('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i','list.txt','-vf','subtitles=sub.ass','-c:v','libx264','-preset','medium','-crf','24','-c:a','aac','-b:a','96k','-movflags','+faststart','out/wife_ep1.mp4')
print('total',round(t,2),'size',os.path.getsize('out/wife_ep1.mp4'))
for tag,off in (('3s',3.0),('10s',10.0)):
    for i in range(N):
        run('ffmpeg','-nostdin','-y','-loglevel','error','-ss','%.2f'%(S[i]+off),'-i','out/wife_ep1.mp4','-frames:v','1','-vf','scale=360:640','g%s%02d.jpg'%(tag,i+1))
    run('ffmpeg','-nostdin','-y','-loglevel','error','-i','g%s%%02d.jpg'%tag,'-vf','tile=4x1','-frames:v','1','out/wife_frames_%s.jpg'%tag)
for s,e,l in cues: print('%.1f-%.1f %s'%(s,e,' / '.join(l)))
