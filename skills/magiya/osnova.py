"""Общее для «Магии»: свой Python с библиотеками, ffmpeg, сведения о видео, шрифт, ошибки по-русски."""
import hashlib, json, os, re, shutil, struct, subprocess, sys
from pathlib import Path

DOM = Path(os.environ.get('MAGIYA_DOM') or Path.home() / '.magiya')     # библиотеки, общие для всех роликов
VENV = DOM / 'venv'
PY = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
VIDEO = {'.mp4', '.mov', '.m4v', '.mkv', '.webm', '.avi', '.mts', '.3gp'}
USTANOVKA = f'python3 "{Path(__file__).with_name("ustanovka.py")}"'


class Beda(Exception):
    """Ошибка, которую можно показать человеку."""


def russkiy_vyvod():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8', errors='replace')


def zapusk(komandy, doc):
    """Перейти в свой Python, если он есть, и выполнить команду."""
    russkiy_vyvod()
    if PY.exists() and Path(sys.prefix).resolve() != VENV.resolve():
        sys.exit(subprocess.call([str(PY), *sys.argv]))
    if len(sys.argv) < 2 or sys.argv[1] not in komandy:
        sys.exit(doc)
    try:
        komandy[sys.argv[1]](*sys.argv[2:])
    except Beda as e:
        sys.exit(f'ОШИБКА: {e}')
    except ImportError as e:
        sys.exit(f'ОШИБКА: не хватает программы ({e.name or e}). Проверка и установка: {USTANOVKA}')
    except FileNotFoundError as e:
        sys.exit(f'ОШИБКА: нет файла {e.filename}. Порядок команд: slova, plan, rezat, proverit, sdat')
    except json.JSONDecodeError as e:
        sys.exit(f'ОШИБКА: в файле настроек опечатка, строка {e.lineno}: {e.msg}')
    except MemoryError:
        sys.exit('ОШИБКА: не хватило памяти. Закрой лишние программы и повтори')


def load(p):
    return json.loads(Path(p).read_text('utf-8'))


def save(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), 'utf-8')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ---------- ffmpeg ----------
_ff = None


def _filtry(f):
    try:
        r = subprocess.run([f, '-hide_banner', '-filters'], capture_output=True, encoding='utf-8', errors='replace')
        return set(re.findall(r'^ [A-Z.|]+ +(\w+)', r.stdout, re.M))
    except OSError:
        return set()


def ffmpeg():
    """(путь, фильтры): из системы, а если там нет субтитров, то из библиотеки imageio-ffmpeg."""
    global _ff
    if _ff:
        return _ff
    varianty = [shutil.which('ffmpeg')]
    try:
        import imageio_ffmpeg
        varianty.append(imageio_ffmpeg.get_ffmpeg_exe())
    except (ImportError, RuntimeError):
        pass
    est = [(f, _filtry(f)) for f in varianty if f]
    est = [q for q in est if {'ass', 'perspective'} <= q[1]]
    if not est:
        raise Beda(f'нет ffmpeg, который умеет субтитры. Проверка и установка: {USTANOVKA}')
    _ff = next((q for q in est if 'zscale' in q[1]), est[0])
    return _ff


PRICHINY = (('No space left', 'кончилось место на диске'),
            ('moov atom not found', 'видео скопировалось не до конца, скопируй его с телефона ещё раз'),
            ('Invalid data found', 'файл повреждён или это не видео'),
            ('Permission denied', 'нет доступа к файлу, возможно, он открыт в другой программе'),
            ('Cannot allocate memory', 'не хватило памяти, закрой лишние программы'),
            ('does not contain any stream', 'в файле нет нужной картинки или звука'))


def ff(*a, cwd=None, bajty=False):
    """Запустить ffmpeg. Вернуть его сообщения или, если bajty, сами данные."""
    r = subprocess.run([ffmpeg()[0], '-hide_banner', '-nostdin', *map(str, a)], capture_output=True, cwd=cwd)
    err = r.stderr.decode('utf-8', 'replace')
    if r.returncode:
        chto = next((t for k, t in PRICHINY if k in err), None)
        if not chto and r.returncode in (-9, 137):
            chto = 'не хватило памяти, закрой лишние программы'
        raise Beda((chto or 'программа ffmpeg остановилась') + '\nПодробности: ' + err[-900:].strip())
    return r.stdout if bajty else err


def info(p):
    """Размер кадра, частота, длина. Читаем из сообщений ffmpeg, ffprobe не нужен."""
    r = subprocess.run([ffmpeg()[0], '-hide_banner', '-nostdin', '-i', str(p)], capture_output=True)
    return razobrat_info(r.stderr.decode('utf-8', 'replace'))


def razobrat_info(t):
    t = t.split('At least one output file')[0]
    chasti = re.split(r'(?m)^ +Stream #', t)
    v = next((c for c in chasti[1:] if 'Video:' in c and 'attached pic' not in c), None)
    if not v:
        raise Beda('видео не открывается. Скопируй его с телефона ещё раз')
    if not any('Audio:' in c for c in chasti[1:]):
        raise Beda('в видео нет звука, распознавать нечего')
    w, h = map(int, re.search(r'[ ,](\d{2,5})x(\d{2,5})', v).groups())
    rot = re.search(r'rotation of (-?[\d.]+)|rotate +: (-?\d+)', v)
    if rot and round(abs(float(rot.group(1) or rot.group(2)))) % 180 == 90:
        w, h = h, w
    fps = re.search(r'([\d.]+) fps', v) or re.search(r'([\d.]+) tbr', v)
    fps = float(fps.group(1)) if fps else 25
    d = re.search(r'Duration: (\d+):(\d+):([\d.]+)', t)
    if not d:
        raise Beda('не видно длину видео, скопируй его с телефона ещё раз')
    return dict(w=w, h=h, fps=min((24, 25, 30, 50, 60), key=lambda f: abs(f - fps)),
                dl=int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)),
                hdr='arib-std-b67' in v or 'smpte2084' in v)


def kadrov(p):
    return int(re.findall(r'frame= *(\d+)', ff('-i', p, '-map', '0:v:0', '-c', 'copy', '-f', 'null', '-'))[-1])


def chernye(p):
    return re.findall(r'black_start:([\d.]+)', ff('-i', p, '-vf', 'blackdetect=d=0.03', '-an', '-f', 'null', '-'))


def razmer(i):
    """Размер готового кадра: длинная сторона не больше 1920."""
    k = min(1, 1920 / max(i['w'], i['h']))
    return int(i['w'] * k / 2) * 2, int(i['h'] * k / 2) * 2


def svet(i):
    """Съёмка HDR с айфона: перевести в обычный цвет."""
    if not i['hdr']:
        return ''
    if 'zscale' in ffmpeg()[1]:
        return ('zscale=t=linear:npl=100,format=gbrpf32le,tonemap=hable:desat=0,'
                'zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p,')
    print('ВНИМАНИЕ: съёмка в HDR, а этот ffmpeg переводит цвет приблизительно. Посмотри, не блёклый ли кадр')
    return 'scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=yuv420p,'


# ---------- шрифт ----------
def _papki_shriftov():
    d = Path.home()
    if os.name == 'nt':
        return [Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts',
                Path(os.environ.get('LOCALAPPDATA', d)) / 'Microsoft/Windows/Fonts']
    if sys.platform == 'darwin':
        return [Path('/System/Library/Fonts/Supplemental'), Path('/Library/Fonts'), d / 'Library/Fonts', Path('/System/Library/Fonts')]
    return [Path('/usr/share/fonts'), Path('/usr/local/share/fonts'), d / '.local/share/fonts', d / '.fonts']


LYUBIMYE = ('arialbd.ttf', 'arial bold.ttf', 'dejavusans-bold.ttf', 'liberationsans-bold.ttf', 'notosans-bold.ttf',
            'opensans-bold.ttf', 'roboto-bold.ttf', 'ubuntu-b.ttf', 'verdanab.ttf', 'verdana bold.ttf', 'segoeuib.ttf')


def imya_shrifta(p):
    """Название шрифта, если в нём есть русские буквы, иначе None."""
    try:
        b = Path(p).read_bytes()
        n = struct.unpack('>H', b[4:6])[0]
        T = {b[12 + 16 * i:16 + 16 * i]: struct.unpack('>I', b[20 + 16 * i:24 + 16 * i])[0] for i in range(n)}
        c, est = T[b'cmap'], False
        for i in range(struct.unpack('>H', b[c + 2:c + 4])[0]):
            o = c + struct.unpack('>I', b[c + 8 + 8 * i:c + 12 + 8 * i])[0]
            f = struct.unpack('>H', b[o:o + 2])[0]
            if f == 4:
                k = struct.unpack('>H', b[o + 6:o + 8])[0]
                konec = struct.unpack(f'>{k // 2}H', b[o + 14:o + 14 + k])
                nach = struct.unpack(f'>{k // 2}H', b[o + 16 + k:o + 16 + 2 * k])
                est = est or any(s <= 0x416 <= e for s, e in zip(nach, konec))
            elif f == 12:
                for j in range(struct.unpack('>I', b[o + 12:o + 16])[0]):
                    s, e = struct.unpack('>II', b[o + 16 + 12 * j:o + 24 + 12 * j])
                    est = est or s <= 0x416 <= e
        if not est:
            return None
        q = T[b'name']
        kol, so = struct.unpack('>HH', b[q + 2:q + 6])
        for i in range(kol):
            pl, _, _, nid, dl, of = struct.unpack('>6H', b[q + 6 + 12 * i:q + 18 + 12 * i])
            if nid == 1 and pl in (0, 3):
                return b[q + so + of:q + so + of + dl].decode('utf-16-be')
    except (OSError, KeyError, struct.error, UnicodeDecodeError):
        pass
    return None


def shrift(R, nuzhen=None):
    """Найти жирный шрифт с русскими буквами, положить рядом с роликом, вернуть его название."""
    F = Path(R) / 'shrift'
    F.mkdir(exist_ok=True)
    if nuzhen and Path(nuzhen).is_file():
        vse = [Path(nuzhen)]
    else:
        vse = [p for d in _papki_shriftov() if d.is_dir() for p in sorted(d.rglob('*')) if p.suffix.lower() in ('.ttf', '.otf')]

        def ochered(p):
            n = p.name.lower()
            kosoy = 'italic' in n or 'oblique' in n
            return (LYUBIMYE.index(n) if n in LYUBIMYE else 50 + 30 * kosoy + (0 if 'bold' in n else 20), n)
        vse.sort(key=ochered)
    for p in vse:
        i = imya_shrifta(p)
        if i and (not nuzhen or Path(nuzhen).is_file() or i.lower() == nuzhen.lower()):
            for o in F.iterdir():
                o.unlink()
            shutil.copyfile(p, F / ('shrift' + p.suffix.lower()))
            return i
    raise Beda(f'не нашёл на компьютере шрифт «{nuzhen}» с русскими буквами' if nuzhen else
               'не нашёл на компьютере ни одного шрифта с русскими буквами. Поставь любой, например Roboto')
