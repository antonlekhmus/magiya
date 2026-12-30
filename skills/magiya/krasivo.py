#!/usr/bin/env python3
"""Украшение готового ролика. Настройки лежат в rabota/ИМЯ/krasivo.json:
  krasivo.py slova    rabota/ИМЯ            слова и их секунды в готовом ролике
  krasivo.py kadry    rabota/ИМЯ С [С ...]  картинка: слева как было, правее как станет
  krasivo.py sobrat   rabota/ИМЯ            собрать rabota/ИМЯ/krasivo.mp4
  krasivo.py proverit rabota/ИМЯ            проверить собранное
Картинка собирается заново из съёмки с теми же вырезами, звук берётся из черновика без изменений."""
import re
from pathlib import Path
from logika import slova_rolika, titry
from montazh import Otchet, lenta, narezat, original_cel, skleit
from osnova import Beda, chernye, ff, info, kadrov, load, razmer, sha, shrift, svet, zapusk


def vse(R):
    R = Path(R)
    S, P = load(R / 'slova.json'), load(R / 'plan.json')
    if 'kuski' not in P or not (R / 'chernovik.mp4').is_file():
        raise Beda('готового ролика ещё нет, сначала montazh.py rezat')
    G = load(R / 'krasivo.json') if (R / 'krasivo.json').exists() else {}
    z = G.get('priblizhenie')
    if z and not any(p['v'] <= z['s'] < z['do'] <= p['v'] + p['dl'] + .02 for p in P['kuski']):
        raise Beda('приближение попадает на стык. Куски ролика: ' + ', '.join(f'{p["v"]:.2f}-{p["v"] + p["dl"]:.2f}' for p in P['kuski']))
    if z and z['do'] - z['s'] < 2 * z.get('plavno', .6):
        raise Beda('приближение слишком короткое, оно не успеет плавно вернуться')
    return R, S, P, G


def cmd_slova(R):
    R, S, P, G = vse(R)
    print('Куски ролика (приближение должно целиком лежать в одном):', ', '.join(f'{p["v"]:.2f}-{p["v"] + p["dl"]:.2f}' for p in P['kuski']))
    for w in slova_rolika(S['slova'], P):
        print(f'{w["n"]:4} {w["s"]:6.2f} {w["do"]:6.2f}  {w["t"]}')


def zoom(G, fps, v=0):
    """Плавное приближение: дробные доли пикселя, поэтому без дрожи. Точка x, y стоит на месте. v: начало куска."""
    z = G['priblizhenie']
    r, x, y = z.get('plavno', .6), z['x'], z['y']

    def st(q):
        return f'(({q})*({q})*({q})*(({q})*(({q})*6-15)+10))'
    t = f'(on/{fps}+{v:.4f})'
    u, w = f"clip(({t}-{z['s']})/{r},0,1)", f"clip(({z['do']}-{t})/{r},0,1)"
    k = f"(1-1/(1+{z['vo'] - 1:.4f}*{st(u)}*{st(w)}))"
    X0, X1 = f'W*{x}*{k}', f'W-W*{1 - x:.4f}*{k}'
    Y0, Y1 = f'H*{y}*{k}', f'H-H*{1 - y:.4f}*{k}'
    p = dict(x0=X0, y0=Y0, x1=X1, y1=Y0, x2=X0, y2=Y1, x3=X1, y3=Y1)
    return 'perspective=' + ':'.join(f"{a}='{b}'" for a, b in p.items()) + ':sense=source:interpolation=cubic:eval=frame,'


def kartinka(S, G, v, d):
    """Фильтры для куска, который в ролике начинается с секунды v и длится d."""
    i, z = S['info'], G.get('priblizhenie')
    W, H = razmer(i)
    k = min(1, 1.5 * W / i['w'])                     # запас чёткости для приближения
    f = svet(i)
    if z and z['s'] < v + d and z['do'] > v:
        f += f'scale={int(i["w"] * k / 2) * 2}:{int(i["h"] * k / 2) * 2},format=yuv420p,' + zoom(G, i['fps'], v)
    return f + f'scale={W}:{H}:flags=lanczos' + (',' + G['cvet'] if G.get('cvet') else '')


def nadpisi(R, S, P, G):
    W, H = razmer(S['info'])
    text, _ = titry(slova_rolika(S['slova'], P), P, W, H, shrift(R, P.get('subtitry', {}).get('shrift')), G)
    (R / 'krasivo.ass').write_text(text, 'utf-8')


def cmd_kadry(R, *ts):
    if not ts:
        raise Beda('назови секунды ролика, которые показать')
    R, S, P, G = vse(R)
    original_cel(S)
    nadpisi(R, S, P, G)
    K, fps, konec = R / 'kadry', S['info']['fps'], P['kuski'][-1]
    K.mkdir(exist_ok=True)
    ts = [min(max(0, float(t)), konec['v'] + konec['dl'] - .1) for t in ts]
    odin = []
    for n, (t, g) in enumerate([(ts[0], {})] + [(t, G) for t in ts]):
        p = next(p for p in reversed(P['kuski']) if p['v'] <= t)
        sdvig = f',setpts=PTS-STARTPTS+{t:.4f}/TB,ass=krasivo.ass:fontsdir=shrift' if n else ''
        f = kartinka(S, g, t, 1 / fps)
        odin.append(f'pokaz_{n}.png')
        ff('-v', 'error', '-y', '-threads', 2, '-ss', f'{p["iz"][0] + t - p["v"]:.3f}', '-i', S['video'], '-map', '0:v:0', '-vf',
           f'fps={fps},{f},setsar=1,format=yuv420p{sdvig},scale=-2:960', '-frames:v', 1, odin[-1], cwd=R)
    ff('-v', 'error', '-y', *[q for o in odin for q in ('-i', o)], '-filter_complex',
       '[0]pad=iw+20:ih:0:0:white[a];[a]' + ''.join(f'[{n}]' for n in range(1, len(odin))) + f'hstack=inputs={len(odin)}',
       '-q:v', 2, 'kadry/krasivo_pokaz.jpg', cwd=R)
    for o in odin:
        (R / o).unlink()
    print('Слева как было, правее как станет:', (K / 'krasivo_pokaz.jpg').resolve())


def cmd_sobrat(R):
    R, S, P, G = vse(R)
    original_cel(S)
    nadpisi(R, S, P, G)
    narezat(R, S, P, lambda v, d: kartinka(S, G, v, d), zvuk=False)
    skleit(R, 'krasivo.ass', 'krasivo.mp4', '-i', 'chernovik.mp4', '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'copy')
    print(f'Собрано: {(R / "krasivo.mp4").as_posix()}, {info(R / "krasivo.mp4")["dl"]:.1f} с')


def cmd_proverit(R):
    R, S, P, G = vse(R)
    d, z, ok, K = R / 'krasivo.mp4', R / 'chernovik.mp4', Otchet(), R / 'kadry'
    W, H = razmer(S['info'])
    ok(sha(S['video']) == S['sha256'], 'съёмка не изменилась')
    a, b = kadrov(d), kadrov(z)
    ok(a == b, f'кадров {a}, в готовом ролике {b}')
    zvuk = [ff('-v', 'error', '-i', f, '-map', '0:a:0', '-f', 'md5', '-', bajty=True) for f in (d, z)]
    ok(zvuk[0] == zvuk[1], 'звук совпадает с готовым роликом точь-в-точь')
    b = chernye(d)
    ok(not b, 'чёрные кадры: ' + (', '.join(b) or 'нет'))
    dl = a / S['info']['fps']                         # границы текста: те же надписи на чёрном фоне
    lg = ff('-f', 'lavfi', '-i', f'color=black:s={W}x{H}:r=10:d={dl}', '-vf', 'ass=krasivo.ass:fontsdir=shrift,bbox=min_val=40', '-f', 'null', '-', cwd=R)
    bb = [tuple(map(int, q)) for q in re.findall(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)', lg)]
    if bb:
        l, r, t, u = min(q[0] for q in bb), W - 1 - max(q[1] for q in bb), min(q[2] for q in bb), max(q[3] for q in bb)
        ok(l >= W * .03 and r >= W * .03 and u < H * .92, f'текст в кадре: слева {l}, справа {r} px, сверху {t}, низ {u} из {H}')
    else:
        ok(False, 'субтитров не видно')
    q = G.get('priblizhenie')
    ts = {min(dl - .1, (w['s'] + w['do']) / 2) for w in slova_rolika(S['slova'], P) if w['n'] in G.get('glavnye', [])}
    if q:
        ts |= {(q['s'] + q['do']) / 2, min(dl - .1, q['do'] + .05)}
    K.mkdir(exist_ok=True)
    for o in K.glob('gotov_*.jpg'):
        o.unlink()
    for t in sorted(ts):
        ff('-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', d, '-frames:v', 1, '-vf', 'scale=-2:960', K / f'gotov_{t:.2f}.jpg')
    lenta(R, d, 0, dl, 12)
    print('Крупные кадры:', (K / 'gotov_*.jpg').as_posix())
    ok.itog()


if __name__ == '__main__':
    zapusk({k[4:]: v for k, v in list(globals().items()) if k.startswith('cmd_')}, __doc__)
