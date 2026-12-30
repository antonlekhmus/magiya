"""Логика «Магии» без видео и нейросетей: вырезы, фразы, субтитры. Нужен только Python."""
import re

FILL = re.compile(r'^(э+|м+|а{2,}|эм+|э+м+|гм+|хм+)$')
KONEC = re.compile(r'[.!?…]$')


def norm(t):
    return re.sub(r'[^а-яa-z0-9]', '', t.lower().replace('ё', 'е'))


def dolgoe(w):
    """Слово звучит подозрительно долго: внутри может быть «э-э» или пауза."""
    return w['do'] - w['s'] > .45 + .09 * len(w['t'])


def seredina(w):
    return (w['s'] + w['do']) / 2


def podognat(slova, tiho):
    """Распознавание часто начинает слово ещё в тишине. Сдвинуть края слов туда, где есть звук."""
    for w in slova:
        for a, b in tiho:
            if a < w['s'] < b < w['do']:
                w['s'] = round(b, 2)
            if w['s'] < a < w['do'] <= b:
                w['do'] = round(a, 2)
    return slova


def ostavit(vyrezy, dlina):
    """Куски записи, которые останутся после вырезов."""
    out, p = [], 0.0
    for a, b in sorted(vyrezy):
        if a - p > .1:
            out.append((p, a))
        p = max(p, b)
    if dlina - p > .1:
        out.append((p, dlina))
    return out


def ostalis(slova, kuski):
    return [w for w in slova if any(a <= seredina(w) < b for a, b in kuski)]


def zadevaet(slova, a, b):
    """Слова, которые вырез a–b разрезает посередине."""
    return [w for w in slova if .06 < min(b, w['do']) - max(a, w['s']) < (w['do'] - w['s']) - .06]


def tihoe_mesto(db, t, dlina, shag=.02):
    """Сдвинуть рез не дальше 0,1 с туда, где тише всего. db: громкость каждые shag секунд."""
    if t <= .05:
        return 0.0
    if t >= dlina - .05:
        return dlina
    a = max(0, int((t - .1) / shag))
    seg = [float(x) for x in db[a:int((t + .1) / shag) + 1]]
    if not seg:
        return t
    cena = []
    for i in range(len(seg)):
        okno = seg[max(0, i - 1):i + 2]
        cena.append(sum(okno) / len(okno) + abs(i - len(seg) / 2) * .3)
    return round((a + cena.index(min(cena)) + .5) * shag, 3)


def povtory(slova):
    """Дословные повторы рядом: пары (первый раз, второй раз), каждая из двух списков слов."""
    k, out = [norm(w['t']) for w in slova], []
    for n in range(len(k)):
        for m in range(n + 1, min(n + 13, len(k))):
            if not k[n] or k[n] != k[m] or (n and k[n - 1] == k[m - 1]):
                continue
            d = 1
            while m + d < len(k) and n + d < m and k[n + d] == k[m + d]:
                d += 1
            if d > 1 or m == n + 1:
                out.append((slova[n:n + d], slova[m:m + d]))
    return out


def slova_rolika(slova, plan):
    """Слова со временем в готовом ролике и с исправлениями из плана."""
    fix = {int(a): b for a, b in plan.get('ispravit', {}).items()}
    out = []
    for w in slova:
        for p in plan['kuski']:
            a, b = p['iz']
            if a <= seredina(w) < b:
                s = p['v'] + max(0, w['s'] - a)
                e = p['v'] + min(p['dl'], w['do'] - a)
                t = fix.get(w['n'], w['t'])
                if t:
                    out.append(dict(n=w['n'], t=t, s=s, do=max(e, s + .05)))
                elif out:
                    out[-1]['do'] = max(out[-1]['do'], e)
                break
    return out


def razbit(ws):
    """Разбить слова на фразы по 2–3: без одиноких слов, миганий и предлогов в конце."""
    def cena(g):
        c = 4 if len(g) == 1 else 0
        if g[-1]['do'] - g[0]['s'] < .35:
            c += 4
        if len(norm(g[-1]['t'])) <= 2:
            c += 6
        if len(' '.join(w['t'] for w in g)) > 19:
            c += 1
        for a, b in zip(g, g[1:]):
            if b['s'] - a['do'] > .35 or KONEC.search(a['t']):
                c += 100
            elif a['t'].endswith(','):
                c += 3
        return c + .5
    best = [(0, [])]
    for i in range(1, len(ws) + 1):
        best.append(min(((best[j][0] + cena(ws[j:i]), best[j][1] + [ws[j:i]])
                         for j in range(max(0, i - 3), i)), key=lambda q: q[0]))
    return best[-1][1]


def frazy(ws, glavnye=()):
    """Фразы для экрана. Главное слово всегда отдельно."""
    out, cur = [], []
    for w in list(ws) + [None]:
        if w is None or w['n'] in glavnye:
            out += razbit(cur)
            cur = []
            if w:
                out.append([w])
        else:
            cur.append(w)
    return out


def vremya(t):
    c = max(0, round(t * 100))
    return f'{c // 360000}:{c // 6000 % 60:02}:{c // 100 % 60:02}.{c % 100:02}'


def cvet(h):
    h = (h or '#FFFFFF').lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', h):
        raise ValueError(f'цвет «{h}» не понял, нужен код вида #FFD400')
    return '&H00' + h[4:6] + h[2:4] + h[0:2]


def vid(plan, W, H):
    """Размер, место и цвет субтитров: из плана или обычные."""
    st = plan.get('subtitry', {})
    return dict(razmer=int(st.get('razmer') or round(.09 * min(W, H))), y=int(st.get('y') or round(H * .7)),
                cvet=st.get('cvet') or '#FFFFFF')


def titry(ws, plan, W, H, shrift, krasivo=None):
    """Файл субтитров ASS. krasivo: настройки украшения, если есть крупные главные слова."""
    v, G = vid(plan, W, H), krasivo or {}
    big, gk = set(G.get('glavnye', [])), G.get('krupno', {})
    phr, ev = frazy(ws, big), []
    for i, g in enumerate(phr):
        s, e = g[0]['s'], max(g[-1]['do'] + .25, g[0]['s'] + .2)
        if i + 1 < len(phr):
            e = min(e, phr[i + 1][0]['s'])
        if e <= s:
            continue
        t = re.sub(r'[,.;:]+$', '', ' '.join(w['t'] for w in g)).replace('{', '(').replace('}', ')')
        if g[0]['n'] in big:
            t, sx = re.sub(r'[,.;:!?…]+$', '', t).upper(), gk.get('uzhe', 80)
            fs = int(min(gk.get('razmer', 230) * min(W, H) / 1080, .88 * W / (len(t) * .74 * sx / 100)))
            tegi = f'\\fs{fs}\\fscx{sx * .8:.0f}\\fscy80\\t(0,120,\\fscx{sx}\\fscy100)'
            ev.append(f'Dialogue: 1,{vremya(s)},{vremya(e)},G,,0,0,0,,{{{tegi}}}{t}')
        else:
            fs = min(v['razmer'], int(.86 * W / (max(map(len, t.split() or ['-'])) * .68)))
            ev.append(f'Dialogue: 0,{vremya(s)},{vremya(e)},S,,0,0,0,,{{\\fs{fs}}}{t}')
    kray = max(2, round(v['razmer'] * .09))

    def stil(imya, size, c, m, y):
        return (f'Style: {imya},{shrift},{size},{cvet(c)},&H0,&H00000000,&H80000000,-1,0,0,0,'
                f'100,100,0,0,1,{kray},0,8,{m},{m},{y},1')
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{stil('S', v['razmer'], v['cvet'], round(W * .07), v['y'])}
{stil('G', 200, gk.get('cvet') or v['cvet'], 10, int(gk.get('y') or v['y']))}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + '\n'.join(ev) + '\n', len(ev)
