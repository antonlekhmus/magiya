"""Быстрые тесты на выдуманных словах. Запуск: python3 -m unittest discover -s tests"""
import re, sys, unittest
from pathlib import Path

NAVYK = Path(__file__).resolve().parents[1] / 'skills' / 'magiya'
sys.path.insert(0, str(NAVYK))
import logika as L
import osnova as O


def slova(t, s=0.0, dlina=.3, mezhdu=.05):
    out = []
    for n, w in enumerate(t.split()):
        out.append(dict(n=n, t=w, s=round(s, 2), do=round(s + dlina, 2)))
        s += dlina + mezhdu
    return out


def plan(kuski, **k):
    v, out = 0.0, []
    for a, b in kuski:
        out.append(dict(iz=[a, b], v=v, dl=b - a))
        v += b - a
    return dict(kuski=out, ostavit=kuski, **k)


class Vyrezy(unittest.TestCase):
    def test_kuski_mezhdu_vyrezami(self):
        self.assertEqual(L.ostavit([(5, 6), (2, 3)], 10), [(0, 2), (3, 5), (6, 10)])

    def test_vyrez_v_nachale_i_konce(self):
        self.assertEqual(L.ostavit([(0, 1), (9, 10)], 10), [(1, 9)])

    def test_peresechenie_i_kroshki(self):
        self.assertEqual(L.ostavit([(2, 5), (3, 4), (5.05, 6)], 10), [(0, 2), (6, 10)])

    def test_bez_vyrezov(self):
        self.assertEqual(L.ostavit([], 7.5), [(0.0, 7.5)])

    def test_slovo_uhodit_celikom(self):
        ws = slova('пеку э-э хлеб')
        k = L.ostavit([(.32, .68)], 1.1)
        self.assertEqual([w['t'] for w in L.ostalis(ws, k)], ['пеку', 'хлеб'])

    def test_zadetoe_slovo(self):
        ws = slova('пеку хлеб')
        self.assertEqual([w['t'] for w in L.zadevaet(ws, .15, .34)], ['пеку'])
        self.assertEqual(L.zadevaet(ws, .3, .35), [])

    def test_slovo_nachinaetsya_so_zvuka(self):
        ws = [dict(t='И', s=1.7, do=2.1), dict(t='хлеб', s=2.1, do=2.9), dict(t='вот', s=1.0, do=1.3)]
        L.podognat(ws, [(1.2, 2.0), (2.6, 4.0)])
        self.assertEqual([(w['s'], w['do']) for w in ws], [(2.0, 2.1), (2.1, 2.6), (1.0, 1.2)])

    def test_rez_idyot_v_tishinu(self):
        db = [-20.0] * 100
        db[52] = db[53] = db[54] = -60.0
        self.assertAlmostEqual(L.tihoe_mesto(db, 1.0, 2.0), 1.07, delta=.011)
        self.assertEqual(L.tihoe_mesto(db, .03, 2.0), 0.0)
        self.assertEqual(L.tihoe_mesto(db, 1.97, 2.0), 2.0)


class Rech(unittest.TestCase):
    def test_povtor_frazy(self):
        p = L.povtory(slova('Я пеку Я пеку хлеб'))
        self.assertEqual([[w['t'] for w in a] for a, _ in p], [['Я', 'пеку']])

    def test_povtor_slova_podryad(self):
        self.assertEqual(len(L.povtory(slova('очень очень вкусно'))), 1)

    def test_ne_povtor(self):
        self.assertEqual(L.povtory(slova('хлеб с маслом и чай с мёдом')), [])

    def test_e_e(self):
        for t in ('Э-э', 'ээ,', 'м-м', 'эм'):
            self.assertTrue(L.FILL.match(L.norm(t)), t)
        for t in ('это', 'мы', 'а', 'эмаль'):
            self.assertFalse(L.FILL.match(L.norm(t)), t)

    def test_dolgoe_slovo(self):
        self.assertTrue(L.dolgoe(dict(s=0, do=1.4, t='хлеб')))
        self.assertFalse(L.dolgoe(dict(s=0, do=.4, t='хлеб')))


class Subtitry(unittest.TestCase):
    def test_vremya_posle_vyreza(self):
        r = L.slova_rolika(slova('пеку э-э хлеб'), plan([(0, .32), (.68, 1.1)]))
        self.assertEqual([w['t'] for w in r], ['пеку', 'хлеб'])
        self.assertAlmostEqual(r[1]['s'], .34, places=2)

    def test_ispravlenie_i_skleennoe_slovo(self):
        r = L.slova_rolika(slova('чат джипити умеет'), plan([(0, 2)], ispravit={'0': 'ChatGPT', '1': ''}))
        self.assertEqual([w['t'] for w in r], ['ChatGPT', 'умеет'])
        self.assertAlmostEqual(r[0]['do'], .65)

    def test_frazy_po_dva_tri(self):
        f = L.frazy(slova('Сегодня я покажу как испечь простой хлеб дома'))
        self.assertTrue(all(2 <= len(g) <= 3 for g in f), f)
        self.assertEqual(sum(map(len, f)), 8)

    def test_fraza_ne_idyot_cherez_tochku(self):
        f = [[w['t'] for w in g] for g in L.frazy(slova('Ставлю в печь. Жду ровно час'))]
        self.assertIn('печь.', [g[-1] for g in f])

    def test_glavnoe_slovo_otdelno(self):
        f = [[w['n'] for w in g] for g in L.frazy(slova('это самый простой хлеб на свете'), {3})]
        self.assertIn([3], f)

    def test_ass(self):
        ws, p = slova('Пеку {простой} хлеб. Очень вкусно'), dict(subtitry=dict(razmer=120, cvet='#FFD400', y=1300))
        t, n = L.titry(ws, p, 1080, 1920, 'Arial', dict(glavnye=[4]))
        self.assertIn('Style: S,Arial,120,&H0000D4FF', t)
        self.assertIn('ВКУСНО', t)
        self.assertNotRegex(t, r'хлеб\.')
        self.assertIn('(простой)', t)
        vr = re.findall(r'Dialogue: \d,([\d:.]+),([\d:.]+)', t)
        self.assertEqual(len(vr), n)
        self.assertTrue(all(a < b for a, b in vr) and all(b <= c for (_, b), (c, _) in zip(vr, vr[1:])))

    def test_plohoy_cvet(self):
        with self.assertRaises(ValueError):
            L.cvet('жёлтый')

    def test_vremya(self):
        self.assertEqual(L.vremya(3661.239), '1:01:01.24')


IPHONE = """Input #0, mov, from 'a.MOV':
  Duration: 00:01:06.46, start: 0.000000, bitrate: 18155 kb/s
  Stream #0:0(und): Video: hevc (Main 10) (hvc1 / 0x31637668), yuv420p10le(tv, bt2020nc/bt2020/arib-std-b67), 3840x2160, 17900 kb/s, 29.98 fps, 29.97 tbr, 600 tbn (default)
    Side data:
      displaymatrix: rotation of -90.00 degrees
  Stream #0:1(und): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp (default)
At least one output file must be specified
"""


class Video(unittest.TestCase):
    def test_iphone(self):
        i = O.razobrat_info(IPHONE)
        self.assertEqual((i['w'], i['h'], i['fps'], i['hdr']), (2160, 3840, 30, True))
        self.assertAlmostEqual(i['dl'], 66.46)
        self.assertEqual(O.razmer(i), (1080, 1920))

    def test_noviy_ffmpeg(self):
        t = IPHONE.replace('Stream #0:0(und)', 'Stream #0:0[0x1](und)').replace('Stream #0:1(und)', 'Stream #0:1[0x2](und)')
        self.assertEqual(O.razobrat_info(t)['h'], 3840)

    def test_net_zvuka(self):
        with self.assertRaisesRegex(O.Beda, 'нет звука'):
            O.razobrat_info(IPHONE.replace('Audio:', 'Data:'))


class Repozitoriy(unittest.TestCase):
    def test_net_chuzhih_putey(self):
        for p in NAVYK.glob('*.*'):
            self.assertNotRegex(p.read_text('utf-8'), r'/root|/home/|/dev/shm', p.name)


if __name__ == '__main__':
    unittest.main()
