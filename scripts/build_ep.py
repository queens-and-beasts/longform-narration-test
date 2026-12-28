import os, re, sys, subprocess, asyncio, urllib.parse, urllib.request, time, textwrap

VOICE = os.environ.get('VOICE', 'ko-KR-SunHiNeural')
RATE = os.environ.get('RATE', '+15%')
NARR, ENG, SRT_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
N = 12

try:
    import edge_tts
    EDGE_OK = True
except Exception as e:
    print('edge-tts import failed', e)
    EDGE_OK = False

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())

async def edge_save(text, fn):
    await edge_tts.Communicate(text, VOICE, rate=RATE, pitch='+2Hz').save(fn)

def tts_line(i, line):
    parts = re.split(r'(?<=[.!?])\s+', line)
    chunks = []; cur = ''
    for p in parts:
        if cur and len(cur) + len(p) > 150:
            chunks.append(cur); cur = p
        else:
            cur = (cur + ' ' + p).strip()
    if cur: chunks.append(cur)
    lst = []
    for j, c in enumerate(chunks):
        fn = 'tts_%02d_%d.mp3' % (i, j)
        done = False
        if EDGE_OK:
            try:
                asyncio.run(edge_save(c, fn)); done = os.path.getsize(fn) > 1000
                print('edge', i, j, os.path.getsize(fn))
            except Exception as e:
                print('edge failed', i, j, repr(e)[:200])
        if not done:
            url = 'https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=ko&q=' + urllib.parse.quote(c)
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            open('g.mp3', 'wb').write(urllib.request.urlopen(req, timeout=60).read())
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'g.mp3', '-af', 'atempo=1.18', '-ar', '44100', '-ac', '2', fn], check=True)
            print('google fallback', i, j); time.sleep(2)
        lst.append(fn)
    with open('n%02d.list' % i, 'w') as f:
        for fn in lst: f.write("file '%s'\n" % fn)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', 'n%02d.list' % i, '-ar', '44100', '-ac', '2', '-c:a', 'libmp3lame', '-b:a', '128k', 'n%02d.mp3' % i], check=True)

ko = [l.strip() for l in open(NARR, encoding='utf-8') if l.strip()]
en = [l.strip() for l in open(ENG, encoding='utf-8') if l.strip()]
assert len(ko) == N and len(en) == N, (len(ko), len(en))
for i, line in enumerate(ko, 1):
    tts_line(i, line)

C = [dur('c%02d.mp4' % i) for i in range(1, N + 1)]
NR = [dur('n%02d.mp3' % i) for i in range(1, N + 1)]
S = [sum(C[:k]) for k in range(N)]
FREEZE = 6.0 if NR[N - 1] + 0.5 > C[N - 1] else 4.0
TOTAL = sum(C) + FREEZE
open('freeze.txt', 'w').write(str(FREEZE))

def split_long(s, limit=110):
    if len(s) <= limit:
        return [s]
    cands = []
    for m in re.finditer(r',\s+|\s+and\s+|\s+but\s+', s):
        if m.group().startswith(','):
            left, right = s[:m.start() + 1], s[m.end():]
        else:
            left, right = s[:m.start()], s[m.end():]
        if len(left) >= 20 and len(right) >= 20:
            cands.append((abs(len(left) - len(s) / 2), left, right))
    if not cands:
        return [s]
    comma = [c for c in cands if c[1].endswith(',')]
    _, left, right = min(comma or cands)
    return split_long(left, limit) + split_long(right, limit)

def wrapcue(u):
    w = 36
    if os.environ.get('SENT_ONLY') and len(textwrap.wrap(u, width=36)) > 3:
        w = -(-len(u) // 3) + 2
    return textwrap.wrap(u, width=w)

def fit2(u):
    if os.environ.get('SENT_ONLY'):
        return [u]
    if len(textwrap.wrap(u, width=36)) <= 3:
        return [u]
    parts = split_long(u, limit=0)
    return parts if len(parts) > 1 else [u]

cues = []
for k in range(N):
    units = []
    for sent in re.split(r'(?<=[.!?])\s+', en[k].strip()):
        for piece in ([sent] if os.environ.get('SENT_ONLY') else split_long(sent)):
            units += fit2(piece)
    tot = sum(len(u) for u in units)
    a = S[k] + 0.8
    b = S[k] + 0.5 + NR[k]
    if k == N - 1:
        b = sum(C) + FREEZE - 0.5
    acc = 0
    for u in units:
        st = a + (b - a) * acc / tot
        acc += len(u)
        cues.append((st, a + (b - a) * acc / tot, wrapcue(u)))

def ts_ass(t):
    cs = int(round(t * 100))
    return '%d:%02d:%02d.%02d' % (cs // 360000, (cs // 6000) % 60, (cs // 100) % 60, cs % 100)

def ts_srt(t):
    ms = int(round(t * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, (ms // 60000) % 60, (ms // 1000) % 60, ms % 1000)

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,32,&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,6,0,2,40,40,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open('sub.ass', 'w', encoding='utf-8') as f:
    f.write(HEADER)
    for s_, e_, lines in cues:
        f.write('Dialogue: 0,%s,%s,Default,,0,0,0,,%s\n' % (ts_ass(s_), ts_ass(e_), '\\N'.join(lines)))
with open(SRT_OUT, 'w', encoding='utf-8') as f:
    for idx, (s_, e_, lines) in enumerate(cues, 1):
        f.write('%d\n%s --> %s\n%s\n\n' % (idx, ts_srt(s_), ts_srt(e_), '\n'.join(lines)))
for name, off in (('frame_times_3s.txt', 3.0), ('frame_times_10s.txt', 10.0)):
    with open(name, 'w') as f:
        for k in range(N):
            f.write('%.2f\n' % (S[k] + off))
with open('frame_times.txt', 'w') as f:
    for k in range(N):
        f.write('%.2f\n' % (S[k] + 0.5 + NR[k] * 0.5))
print('clip durations', [round(c, 2) for c in C])
print('narration durations', [round(x, 2) for x in NR])
print('total with freeze', round(TOTAL, 2))
for s_, e_, lines in cues:
    print('%.2f-%.2f %s' % (s_, e_, ' / '.join(lines)))
import os, re, sys, subprocess, asyncio, urllib.parse, urllib.request, time, textwrap

VOICE = os.environ.get('VOICE', 'ko-KR-SunHiNeural')
RATE = os.environ.get('RATE', '+15%')
NARR, ENG, SRT_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
N = 12

try:
    import edge_tts
    EDGE_OK = True
except Exception as e:
    print('edge-tts import failed', e)
    EDGE_OK = False

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())

async def edge_save(text, fn):
    await edge_tts.Communicate(text, VOICE, rate=RATE, pitch='+2Hz').save(fn)

def tts_line(i, line):
    parts = re.split(r'(?<=[.!?])\s+', line)
    chunks = []; cur = ''
    for p in parts:
        if cur and len(cur) + len(p) > 150:
            chunks.append(cur); cur = p
        else:
            cur = (cur + ' ' + p).strip()
    if cur: chunks.append(cur)
    lst = []
    for j, c in enumerate(chunks):
        fn = 'tts_%02d_%d.mp3' % (i, j)
        done = False
        if EDGE_OK:
            try:
                asyncio.run(edge_save(c, fn)); done = os.path.getsize(fn) > 1000
                print('edge', i, j, os.path.getsize(fn))
            except Exception as e:
                print('edge failed', i, j, repr(e)[:200])
        if not done:
            url = 'https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=ko&q=' + urllib.parse.quote(c)
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            open('g.mp3', 'wb').write(urllib.request.urlopen(req, timeout=60).read())
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'g.mp3', '-af', 'atempo=1.18', '-ar', '44100', '-ac', '2', fn], check=True)
            print('google fallback', i, j); time.sleep(2)
        lst.append(fn)
    with open('n%02d.list' % i, 'w') as f:
        for fn in lst: f.write("file '%s'\n" % fn)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', 'n%02d.list' % i, '-ar', '44100', '-ac', '2', '-c:a', 'libmp3lame', '-b:a', '128k', 'n%02d.mp3' % i], check=True)

ko = [l.strip() for l in open(NARR, encoding='utf-8') if l.strip()]
en = [l.strip() for l in open(ENG, encoding='utf-8') if l.strip()]
assert len(ko) == N and len(en) == N, (len(ko), len(en))
for i, line in enumerate(ko, 1):
    tts_line(i, line)

C = [dur('c%02d.mp4' % i) for i in range(1, N + 1)]
NR = [dur('n%02d.mp3' % i) for i in range(1, N + 1)]
S = [sum(C[:k]) for k in range(N)]
FREEZE = 6.0 if NR[N - 1] + 0.5 > C[N - 1] else 4.0
TOTAL = sum(C) + FREEZE
open('freeze.txt', 'w').write(str(FREEZE))

def split_long(s, limit=110):
    if len(s) <= limit:
        return [s]
    cands = []
    for m in re.finditer(r',\s+|\s+and\s+|\s+but\s+', s):
        if m.group().startswith(','):
            left, right = s[:m.start() + 1], s[m.end():]
        else:
            left, right = s[:m.start()], s[m.end():]
        if len(left) >= 20 and len(right) >= 20:
            cands.append((abs(len(left) - len(s) / 2), left, right))
    if not cands:
        return [s]
    comma = [c for c in cands if c[1].endswith(',')]
    _, left, right = min(comma or cands)
    return split_long(left, limit) + split_long(right, limit)

def wrapcue(u):
    w = 36
    if os.environ.get('SENT_ONLY') and len(textwrap.wrap(u, width=36)) > 3:
        w = -(-len(u) // 3) + 2
    return textwrap.wrap(u, width=w)

def fit2(u):
    if os.environ.get('SENT_ONLY'):
        return [u]
    if len(textwrap.wrap(u, width=36)) <= 3:
        return [u]
    parts = split_long(u, limit=0)
    return parts if len(parts) > 1 else [u]

cues = []
for k in range(N):
    units = []
    for sent in re.split(r'(?<=[.!?])\s+', en[k].strip()):
        for piece in ([sent] if os.environ.get('SENT_ONLY') else split_long(sent)):
            units += fit2(piece)
    tot = sum(len(u) for u in units)
    a = S[k] + 0.8
    b = S[k] + 0.5 + NR[k]
    if k == N - 1:
        b = sum(C) + FREEZE - 0.5
    acc = 0
    for u in units:
        st = a + (b - a) * acc / tot
        acc += len(u)
        cues.append((st, a + (b - a) * acc / tot, wrapcue(u)))

def ts_ass(t):
    cs = int(round(t * 100))
    return '%d:%02d:%02d.%02d' % (cs // 360000, (cs // 6000) % 60, (cs // 100) % 60, cs % 100)

def ts_srt(t):
    ms = int(round(t * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, (ms // 60000) % 60, (ms // 1000) % 60, ms % 1000)

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,32,&H00FFFFFF,&H000000FF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,3,6,0,2,40,40,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open('sub.ass', 'w', encoding='utf-8') as f:
    f.write(HEADER)
    for s_, e_, lines in cues:
        f.write('Dialogue: 0,%s,%s,Default,,0,0,0,,%s\n' % (ts_ass(s_), ts_ass(e_), '\\N'.join(lines)))
with open(SRT_OUT, 'w', encoding='utf-8') as f:
    for idx, (s_, e_, lines) in enumerate(cues, 1):
        f.write('%d\n%s --> %s\n%s\n\n' % (idx, ts_srt(s_), ts_srt(e_), '\n'.join(lines)))
for name, off in (('frame_times_3s.txt', 3.0), ('frame_times_10s.txt', 10.0)):
    with open(name, 'w') as f:
        for k in range(N):
            f.write('%.2f\n' % (S[k] + off))
with open('frame_times.txt', 'w') as f:
    for k in range(N):
        f.write('%.2f\n' % (S[k] + 0.5 + NR[k] * 0.5))
print('clip durations', [round(c, 2) for c in C])
print('narration durations', [round(x, 2) for x in NR])
print('total with freeze', round(TOTAL, 2))
for s_, e_, lines in cues:
    print('%.2f-%.2f %s' % (s_, e_, ' / '.join(lines)))
