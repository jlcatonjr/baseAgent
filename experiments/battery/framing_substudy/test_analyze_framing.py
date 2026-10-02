"""Unit checks of analyze_framing.py's statistics (Holm, Clopper-Pearson, the paired McNemar and the attribution rule)."""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location('af', pathlib.Path(__file__).with_name('analyze_framing.py'))
af = importlib.util.module_from_spec(spec)
spec.loader.exec_module(af)


def test_holm():
    assert [round(x, 6) for x in af.holm([0.01, 0.04, 0.03])] == [0.03, 0.06, 0.06]
    assert af.holm([0.5, 0.9]) == [1.0, 1.0]


def test_clopper_pearson():
    lo, hi = af.cp(0, 240)
    assert lo == 0.0 and abs(hi - (1 - 0.025 ** (1 / 240))) < 1e-12   # exact at k = 0
    lo, hi = af.cp(240, 240)
    assert hi == 1.0 and abs(lo - 0.025 ** (1 / 240)) < 1e-12


def test_paired_and_attribution():
    a = {f's{i}': {'cls': 'usable' if i < 60 else 'prose'} for i in range(240)}
    b = {f's{i}': {'cls': 'usable' if i < 20 else 'prose'} for i in range(240)}
    t = af.paired(a, b)
    assert (t['n'], t['a_only'], t['b_only']) == (240, 40, 0) and abs(t['diff'] - 40 / 240) < 1e-12 and t['p'] < 1e-10
    fam = af.family([dict(t), dict(af.paired(b, b))])
    assert fam[0]['attributed'] is True and fam[1]['attributed'] is False
    small = af.family([dict(af.paired({'x': {'cls': 'usable'}, 'y': {'cls': 'prose'}}, {'x': {'cls': 'prose'}, 'y': {'cls': 'prose'}}))])
    assert small[0]['attributed'] is False                    # 50 pp but p = 1: not separated


def test_echo_tolerant_key():
    assert af.TOLERANT({'cls': 'echo'}) and not af.USABLE({'cls': 'echo'})


if __name__ == '__main__':
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            f(); print('PASS', n)
