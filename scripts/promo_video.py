"""Make SPASM promo videos with voiceover and music, in English, Chinese and Hindi.

Usage: python3 scripts/promo_video.py [--lang en,zh,hi] [--only id1,id2] [--out promo_out]
Content comes from scripts/promo/specs.json (rebuild with: node scripts/promo/specs.mjs) and the
translations in scripts/promo/trans_zh.json and trans_hi.json.
Writes <out>/<lang>/<id>.mp4 (1080x1920, H.264 + AAC).

Needs: pip install piper-tts playwright numpy; ffmpeg; Piper voices in ~/voices
(en_GB-cori-high, zh_CN-huayan-medium, hi_IN-priyamvada-medium from huggingface.co/rhasspy/piper-voices);
the Devanagari font in scripts/promo/fonts (from @fontsource/noto-sans-devanagari).
"""
import argparse, json, os, subprocess, sys, tempfile, wave
import numpy as np
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
P = os.path.join(HERE, 'promo')
VOICES = os.path.expanduser(os.environ.get('PIPER_VOICES', '~/voices'))
VOICE = {'en': 'en_GB-cori-high', 'zh': 'zh_CN-huayan-medium', 'hi': 'hi_IN-priyamvada-medium'}
SR = 44100
XF = 0.35  # crossfade between scenes, seconds

specs = json.load(open(os.path.join(P, 'specs.json'), encoding='utf-8'))
TR = {l: json.load(open(os.path.join(P, f'trans_{l}.json'), encoding='utf-8')) for l in ('zh', 'hi')}

def pct(x): return f'{round(x * 100)}%'
def pct_say(x, lang):
    n = round(x * 100)
    if lang == 'en': return 'one hundred percent' if n == 100 else f'{n} percent'
    if lang == 'zh': return '百分之' + {10: '十', 20: '二十', 30: '三十', 40: '四十', 50: '五十', 60: '六十', 70: '七十', 80: '八十', 90: '九十', 100: '一百'}[n]
    return {10: 'दस', 20: 'बीस', 30: 'तीस', 40: 'चालीस', 50: 'पचास', 60: 'साठ', 70: 'सत्तर', 80: 'अस्सी', 90: 'नब्बे', 100: 'सौ'}[n] + ' प्रतिशत'

def tn(name, lang): return name if lang == 'en' else TR[lang]['names'].get(name, name)
def say_clean(t): return t.replace('“', '"').replace('”', '"').replace('’', "'").replace('…', '...').replace('*', '')

# Text for the explainer and end cards. Chinese and Hindi lean on baby names and English names.
EXPLAIN = {
    'en': {
        'title': 'What is SPASM?',
        'base': ['A free app by author David Hocking: 5,755 first names, each written up and scored on 10 traits',
                 'The total is the Hocko score. It puts every name in one of 9 personality types'],
        'name': 'Add a partner\'s name for a couple score and a bedroom score',
        'couple': 'Couple score: do your types get along? Bedroom score: do your adventurous sides match? 100% is perfect',
        'cupboard': 'Every name is also rated 1 to 5 for adventurousness: 1 is The Homebody, 5 is The Explorer',
        'vo_base': 'SPASM is a free app by author David Hocking. He scored five thousand seven hundred first names on ten traits, like charisma and humour. The total puts every name in one of nine personality types.',
        'vo_name': ' {name} is {type}. Add a partner, and get a couple score and a bedroom score.',
        'vo_couple': ' The couple score is how well your types get along. The bedroom score, how well your adventurous sides match.',
        'vo_cupboard': ' Every name is also rated one to five for adventurousness. One is The Homebody. Five is The Explorer.',
    },
    'zh': {
        'title': 'SPASM 是什么？',
        'base': ['作家 David Hocking 写的免费应用，5,700多个英文名，每个都有性格解读', '起英文名：先看看这个名字代表什么性格', '给宝宝起名：输入父母双方的名字，推荐最合适的宝宝名字'],
        'name': '还能测你们俩的恋爱匹配度',
        'couple': '情侣分看性格合不合拍，卧室分看热情配不配，100%就是完美',
        'cupboard': '每个名字还有1到5的“冒险指数”：1是宅家型，5是探险家',
        'vo_base': 'SPASM 是作家大卫·霍金写的免费应用，五千七百多个英文名，每个都有性格解读。起英文名，先看看它代表什么性格。给宝宝起名，输入父母的名字，它会推荐最合适的名字。',
        'vo_name': '',
        'vo_couple': '还能测情侣匹配度。',
        'vo_cupboard': '',
    },
    'hi': {
        'title': 'SPASM क्या है?',
        'base': ['लेखक डेविड हॉकिंग का मुफ़्त ऐप: 5,700 से ज़्यादा अंग्रेज़ी नाम, हर नाम का व्यक्तित्व विवरण', 'बच्चे का नाम चुनें: माता-पिता दोनों के नाम डालें, ऐप सबसे अच्छे नाम सुझाएगा', 'अंग्रेज़ी नाम रखने से पहले देखें कि वह क्या कहता है'],
        'name': 'दो नाम डालें और देखें आपकी जोड़ी कैसी है',
        'couple': 'कपल स्कोर: स्वभाव मिलता है या नहीं। बेडरूम स्कोर: जोश मिलता है या नहीं। 100% यानी परफ़ेक्ट',
        'cupboard': 'हर नाम को रोमांच के लिए 1 से 5 अंक मिलते हैं: 1 यानी घरेलू, 5 यानी खोजी',
        'vo_base': 'SPASM लेखक डेविड हॉकिंग का मुफ़्त ऐप है, जिसमें पाँच हज़ार सात सौ से ज़्यादा अंग्रेज़ी नाम हैं। बच्चे का नाम चुनना है? माता-पिता के नाम डालिए, ऐप सबसे अच्छे नाम सुझाएगा। अंग्रेज़ी नाम रखने से पहले देखिए कि वह क्या कहता है।',
        'vo_name': '',
        'vo_couple': ' जोड़ी का स्कोर भी देखिए।',
        'vo_cupboard': '',
    },
}
CTA = {
    'en': {'name': 'Look up your name, your partner\'s and your mates\'', 'couple': 'Put in your name and your partner\'s. Then tag them.',
           'cupboard': 'Which one is yours? Tag the Explorer you know.', 'fine': 'Free. 5,700+ names written by David Hocking.',
           'vo': 'Look up your name, your partner\'s and your mates\', at spasm dot pro. It\'s free.'},
    'zh': {'all': '起英文名、给宝宝起名，先查一查', 'fine': '免费 · 支持中文 · 5,700多个名字，全部由 David Hocking 亲笔撰写', 'vo': '免费使用，支持中文。网址就在屏幕上。'},
    'hi': {'all': 'बच्चे का नाम या अंग्रेज़ी नाम चुनने से पहले देखिए', 'fine': 'मुफ़्त · हिंदी में भी · 5,700+ नाम, सब डेविड हॉकिंग के लिखे',
           'vo': 'यह मुफ़्त है, और हिंदी में भी चलता है। स्पैज़्म डॉट प्रो पर जाइए।'},
}

def scenes_for(sp, lang):
    k = sp['kind']; ex = EXPLAIN[lang]; out = []
    def explain(extra_key, vo_extra):
        steps = ex['base'] + [ex[extra_key]]
        return {'t': 'explain', 'title': ex['title'], 'steps': steps}, ex['vo_base'] + vo_extra
    def cta():
        c = CTA[lang]
        return {'t': 'cta', 'cta': c.get(k, c['name']) if lang == 'en' else c['all'], 'fine': c['fine']}, c['vo']
    lab = lambda d: d[lang]
    if k == 'name':
        n, local = sp['name'], tn(sp['name'], lang)
        g = {'en': ('Male', 'Female'), 'zh': ('男', '女'), 'hi': ('पुरुष', 'महिला')}[lang][0 if sp['gender'] == 'M' else 1]
        hook = {'en': ('What does your name say about you?', 'Know one? Tag them.', f'What does the name {n} say about you?'),
                'zh': ('你的英文名说明了什么？', '认识叫这个名字的人吗？@他们', f'{local}这个英文名，说明了什么？'),
                'hi': ('आपका नाम आपके बारे में क्या कहता है?', 'कोई इस नाम का है? उसे टैग करें', f'{local} नाम आपके बारे में क्या कहता है?')}[lang]
        big = n if lang == 'en' else f'{n}<div style="font-size:.5em;font-weight:400;margin-top:10px">{local}</div>'
        out.append(({'t': 'hook', 'kicker': hook[0], 'big': big, 'sub': hook[1]}, hook[2]))
        text = sp['desc'] if lang == 'en' else TR[lang]['text'][sp['id']]
        out.append(({'t': 'name', 'big': n + ('' if lang == 'en' else f' <span style="font-size:.55em;font-weight:400">{local}</span>'),
                     'chips': [['blue', g], ['', lab(sp['type'])]], 'quote': text, 'en': None if lang == 'en' else sp['desc']},
                    f'{local}. {lab(sp["type"])}. ' + text if lang == 'en' else f'{local}，{lab(sp["type"])}。' + text if lang == 'zh' else f'{local}। {lab(sp["type"])}। ' + text))
        out.append(explain('name', ex['vo_name'].format(name=local, type=lab(sp['type']))))
    elif k == 'couple':
        a, b = sp['a'], sp['b']; la, lb = tn(a['name'], lang), tn(b['name'], lang)
        hook = {'en': ('', 'Should they?', f'{a["name"]} and {b["name"]}. Should they?'), 'zh': ('', '他们合适吗？', f'{la}和{lb}，合适吗？'),
                'hi': ('', 'क्या इनकी जोड़ी जमेगी?', f'{la} और {lb}। क्या इनकी जोड़ी जमेगी?')}[lang]
        out.append(({'t': 'hook', 'big': f'{a["name"]}<br><span style="color:#ef4f9a">+</span><br>{b["name"]}', 'mid': True, 'sub': hook[1]}, hook[2]))
        l1, l2 = {'en': ('as a couple', 'in the bedroom'), 'zh': ('情侣匹配度', '卧室匹配度'), 'hi': ('जोड़ी के रूप में', 'बेडरूम में')}[lang]
        vo = {'en': f'As a couple, {pct_say(sp["couple"], lang)}. In the bedroom, {pct_say(sp["bedroom"], lang)}.',
              'zh': f'情侣匹配度，{pct_say(sp["couple"], lang)}。卧室匹配度，{pct_say(sp["bedroom"], lang)}。',
              'hi': f'जोड़ी के रूप में {pct_say(sp["couple"], lang)}। बेडरूम में {pct_say(sp["bedroom"], lang)}।'}[lang]
        out.append(({'t': 'scores', 'big': f'{a["name"]} + {b["name"]}', 'p1': pct(sp['couple']), 'l1': l1, 'p2': pct(sp['bedroom']), 'l2': l2}, vo))
        text = sp['text'] if lang == 'en' else TR[lang]['text'][sp['id']]
        out.append(({'t': 'couple', 'chips': [['purple', f'{a["name"]}: {lab(a["adv"])}'], ['', f'{b["name"]}: {lab(b["adv"])}']], 'quote': text,
                     'en': None if lang == 'en' else sp['text']}, text))
        out.append(explain('couple', ex['vo_couple']))
    elif k == 'cupboard':
        L = sp['labels']
        hook = {'en': ('Which names have a Play Cupboard?',) * 2, 'zh': ('哪些名字有“游戏柜”？',) * 2, 'hi': ('किन नामों के पास “प्ले कपबोर्ड” है?',) * 2}[lang]
        out.append(({'t': 'hook', 'big': hook[0], 'mid': True}, hook[1]))
        def grid(ns): return [' · '.join(ns[i:i + 3]) for i in range(0, len(ns), 3)]
        for key, c in (('explorer', ''), ('homebody', 'purple')):
            ns = sp[key]; line = L[key + 'Line'][lang]
            vo = {'en': f'{L[key]["en"]}. {line} Names like {", ".join(ns[:3])}, and {ns[6]}.', 'zh': f'{L[key]["zh"]}：{line}', 'hi': f'{L[key]["hi"]}: {line}'}[lang]
            out.append(({'t': 'list', 'c': c, 'chip': L[key][lang], 'line': f'"{line}"', 'names': grid(ns)}, vo))
        out.append(explain('cupboard', ex['vo_cupboard']))
    elif k == 'picker':
        hook = {'zh': ('起英文名<br>要小心！', '起英文名之前，先看看它说明了什么。', '起英文名要小心！先看看这个名字说明了什么。'),
                'hi': ('बच्चे का नाम<br>सोच-समझकर!', 'नाम रखने से पहले देखिए कि वह क्या कहता है।', 'बच्चे का नाम सोच-समझकर रखिए! पहले देखिए कि नाम क्या कहता है।')}[lang]
        out.append(({'t': 'hook', 'big': hook[0], 'mid': True, 'sub': hook[1]}, hook[2]))
        cards = [{'n': p['name'], 'local': tn(p['name'], lang), 't': f'{p["type"][lang]} · {p["type"]["en"]}', 'p': p['typeLine'][lang], 'en': p['typeLine']['en']} for p in sp['people']]
        sep = '，' if lang == 'zh' else ', '; end = '。' if lang == 'zh' else '। '
        vo = ''.join(f'{tn(p["name"], lang)}{sep}{p["type"][lang]}{sep}{p["typeLine"][lang].rstrip("।。")}{end}' for p in sp['people'])
        out.append(({'t': 'cards', 'cards': cards}, vo))
        out.append(explain('name', ''))
    out.append(cta())
    return out

def tts(text, lang, path):
    r = subprocess.run([sys.executable, '-m', 'piper', '-m', os.path.join(VOICES, VOICE[lang] + '.onnx'), '-f', path + '.raw.wav', '--sentence-silence', '0.25'],
                       input=say_clean(text).encode(), capture_output=True)
    if r.returncode: raise RuntimeError(r.stderr.decode()[-500:])
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path + '.raw.wav', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def load_music():
    p = os.path.join(P, 'music.wav')
    if not os.path.exists(p): subprocess.run([sys.executable, os.path.join(P, 'music.py'), p], check=True)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def route(r):
    u = r.request.url.split('://', 1)[1].split('/', 1)[1].split('?')[0]
    if u.startswith('promo-fonts/'): f = os.path.join(P, 'fonts', u.split('/', 1)[1])
    elif u in ('', 'template.html'): f = os.path.join(P, 'template.html')
    else: f = os.path.join(ROOT, 'public', u)
    if os.path.exists(f): r.fulfill(path=f)
    else: r.fulfill(status=404, body='')

def make(page, sp, lang, outdir, music, tmp):
    scenes = scenes_for(sp, lang)
    clips, durs, vos = [], [], []
    for i, (sc, vo) in enumerate(scenes):
        a = tts(vo, lang, os.path.join(tmp, f'v{i}'))
        page.evaluate('([s, l]) => render(s, l)', [sc, lang]); page.wait_for_timeout(60)
        png = os.path.join(tmp, f's{i}.png'); page.screenshot(path=png)
        d = max(2.4, len(a) / SR + 0.95); clips.append(png); durs.append(d); vos.append(a)
    total = sum(durs) - XF * (len(durs) - 1)
    # Audio: voice placed at each scene start, music underneath, ducked while the voice speaks.
    n = int(total * SR) + SR; voice = np.zeros(n, np.float32); t0 = 0.0
    for d, a in zip(durs, vos):
        s = int((t0 + 0.4) * SR); voice[s:s + len(a)] += a[:max(0, n - s)]; t0 += d - XF
    m = np.tile(music, int(n / len(music)) + 1)[:n]
    env = np.convolve((np.abs(voice) > 0.01).astype(np.float32), np.ones(int(0.3 * SR)) / (0.3 * SR), 'same')
    duck = 0.32 - 0.22 * np.clip(env * 4, 0, 1)
    fade = np.ones(n); fl = int(1.5 * SR); end = int(total * SR); fade[end - fl:end] = np.linspace(1, 0, fl); fade[end:] = 0
    fade[:int(0.5 * SR)] = np.linspace(0, 1, int(0.5 * SR))
    mix = voice * 1.0 / max(1e-3, np.max(np.abs(voice))) * 0.9 + m * duck * fade
    mix = np.clip(mix[:end], -1, 1)
    wav = os.path.join(tmp, 'mix.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    # Video: stills with a slow push-in, crossfaded.
    args = ['ffmpeg', '-v', 'error', '-y']
    for c, d in zip(clips, durs): args += ['-loop', '1', '-t', f'{d:.3f}', '-i', c]
    args += ['-i', wav]
    fc = []; fr = 30
    for i, d in enumerate(durs):
        fc.append(f'[{i}:v]scale=1188:2112,zoompan=z=\'1+0.0004*on\':x=\'iw/2-(iw/zoom/2)\':y=\'ih/2-(ih/zoom/2)\':d={int(d * fr) + 2}:s=1080x1920:fps={fr},format=yuv420p,setsar=1[c{i}]')
    last = 'c0'; off = 0.0
    for i in range(1, len(durs)):
        off += durs[i - 1] - XF
        fc.append(f'[{last}][c{i}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}]'); last = f'x{i}'
    out = os.path.join(outdir, sp['id'] + ('' if lang == 'en' or sp.get('only') else f'-{lang}') + '.mp4')
    args += ['-filter_complex', ';'.join(fc), '-map', f'[{last}]', '-map', f'{len(durs)}:a', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '30', '-maxrate', '1500k', '-bufsize', '3000k',
             '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', '-shortest', out]
    subprocess.run(args, check=True)
    return out, total

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--lang', default='en,zh,hi'); ap.add_argument('--only', default=''); ap.add_argument('--out', default='promo_out')
    a = ap.parse_args(); langs = a.lang.split(','); only = set(filter(None, a.only.split(',')))
    music = load_music()
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={'width': 1080, 'height': 1920})
        page.route('**/*', route); page.goto('http://promo.local/template.html'); page.wait_for_timeout(500); page.evaluate('document.fonts.ready')
        for lang in langs:
            od = os.path.join(a.out, lang); os.makedirs(od, exist_ok=True)
            for sp in specs:
                if only and sp['id'] not in only: continue
                if sp.get('only') and sp['only'] != lang: continue
                with tempfile.TemporaryDirectory() as tmp:
                    o, t = make(page, sp, lang, od, music, tmp); print(f'{o}  {t:.1f}s', flush=True)
        b.close()

if __name__ == '__main__':
    main()
