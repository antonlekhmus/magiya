#!/usr/bin/env python3
"""Проверка и установка программ для «Магии».
  ustanovka.py             показать, чего не хватает (ничего не меняет)
  ustanovka.py --postavit  поставить недостающее в папку .magiya пользователя и проверить распознавание"""
import subprocess, sys, tempfile, urllib.request
from pathlib import Path
from osnova import DOM, PY, VENV, Beda, russkiy_vyvod

BIBLIOTEKI = ['faster-whisper', 'av<19', 'numpy', 'imageio-ffmpeg']     # с av 19 faster-whisper падает (metadata_errors)
PROVERKA = '''
import sys; sys.path.insert(0, sys.argv[1])
import numpy, imageio_ffmpeg, av, faster_whisper
from osnova import ffmpeg, shrift
assert int(av.__version__.split('.')[0]) < 19, 'av'
print('ffmpeg:', ffmpeg()[0]); print('шрифт:', shrift(sys.argv[2]))
from montazh import asr, MODEL
if sys.argv[3] == '1':
    asr(numpy.zeros(16000, numpy.float32)); print('распознавание речи: работает')
else:
    from faster_whisper.utils import download_model
    download_model(MODEL, local_files_only=True); print('модель речи: на месте')
'''


def proverit(vklyuchaya_model):
    if not PY.exists():
        return False, ''
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([str(PY), '-X', 'utf8', '-c', PROVERKA, str(Path(__file__).resolve().parent), d, '1' if vklyuchaya_model else '0'],
                           capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode == 0, r.stdout + ('' if r.returncode == 0 else r.stderr[-900:])


def shag(imya, *a):
    print(imya, flush=True)
    r = subprocess.run([str(x) for x in a], capture_output=True, encoding='utf-8', errors='replace')
    if r.returncode:
        raise Beda(f'не получилось: {imya}\n{(r.stdout + r.stderr)[-1200:]}')


def sozdat_python():
    DOM.mkdir(parents=True, exist_ok=True)
    try:
        shag('1/3 Готовлю место для библиотек', sys.executable, '-m', 'venv', '--clear', VENV)
    except Beda:                                      # на Linux часто нет ensurepip: ставим pip сами
        shag('1/3 Готовлю место для библиотек, второй способ', sys.executable, '-m', 'venv', '--clear', '--without-pip', VENV)
        with tempfile.TemporaryDirectory() as d:
            g = Path(d) / 'get-pip.py'
            urllib.request.urlretrieve('https://bootstrap.pypa.io/get-pip.py', g)
            shag('    ставлю pip', PY, g)


def main():
    russkiy_vyvod()
    if sys.version_info < (3, 9):
        raise Beda('нужен Python 3.9 или новее: https://www.python.org/downloads/')
    ok, t = proverit(False)
    if ok:
        print(t + 'ВСЁ ГОТОВО')
        return
    if '--postavit' not in sys.argv:
        print('НЕ ХВАТАЕТ программ для монтажа: распознавание речи (faster-whisper с моделью), монтаж видео (ffmpeg).\n'
              f'Поставить их в папку {DOM}: ustanovka.py --postavit')
        sys.exit(1)
    if not PY.exists():
        sozdat_python()
    shag('2/3 Ставлю распознавание речи и ffmpeg', PY, '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '--no-cache-dir', *BIBLIOTEKI)
    print('3/3 Скачиваю модель речи и проверяю её', flush=True)
    ok, t = proverit(True)
    if not ok:
        raise Beda('проверка не прошла\n' + t)
    print(t + 'ВСЁ ГОТОВО')


if __name__ == '__main__':
    try:
        main()
    except (Beda, OSError) as e:
        sys.exit(f'ОШИБКА: {e}')
