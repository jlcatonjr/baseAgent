#!/usr/bin/env python3
"""Fill the report's table markers from tables.md, then build the self-contained HTML.

gpu-compute-estimates.md keeps its imports (report.css, figures/wallclock-vs-gpus.svg, the data files) and gets its
tables copied in between <!-- table:N --> and <!-- /table:N --> from tables.md (written by estimate.py).
gpu-compute-estimates.html is standalone: pandoc --self-contained inlines the CSS, and the figure's <img> is replaced
by the SVG markup itself so that its hover titles and dark-mode colours work. Needs pandoc (2.12 or later)."""
import os, re, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MD = os.path.join(ROOT, 'gpu-compute-estimates.md')
HTML = os.path.join(ROOT, 'gpu-compute-estimates.html')


def tables():
    text = open(os.path.join(ROOT, 'tables.md')).read()
    parts = re.split(r'^(?=### Table \d+\.)', text, flags=re.M)
    out = {}
    for p in parts:
        m = re.match(r'### Table (\d+)\.', p)
        if m:
            out[m.group(1)] = p.strip()
    return out


def fill(md, tabs):
    for n, body in tabs.items():
        pat = re.compile(rf'<!-- table:{n} -->.*?<!-- /table:{n} -->', re.S)
        if not pat.search(md):
            raise SystemExit(f'no marker for table {n}')
        md = pat.sub(lambda _: f'<!-- table:{n} -->\n{body}\n\n<!-- /table:{n} -->', md)
    return md


def main():
    md = fill(open(MD).read(), tables())
    open(MD, 'w').write(md)
    svg = open(os.path.join(ROOT, 'figures', 'wallclock-vs-gpus.svg')).read()
    inline = re.sub(r'<img src="figures/wallclock-vs-gpus.svg"[^>]*/>', lambda _: svg.replace('\n', ''), md, count=1)
    if inline == md:
        raise SystemExit('figure <img> not found')
    with tempfile.NamedTemporaryFile('w', suffix='.md', dir=ROOT, delete=False) as f:
        f.write(inline); tmp = f.name
    try:
        subprocess.run(['pandoc', tmp, '--from', 'markdown', '--to', 'html5', '--standalone', '--self-contained',
                        '--css', 'report.css', '--metadata', 'pagetitle=GPU compute estimates',
                        '--resource-path', ROOT, '-o', HTML], check=True, cwd=ROOT)
    finally:
        os.remove(tmp)
    html = open(HTML).read()
    # theme-aware page: let the page's colour tokens follow the OS setting (report.css) and keep tables scrollable
    html = re.sub(r'<!--\[if lt IE 9\]>.*?<!\[endif\]-->\s*', '', html, flags=re.S)   # no external script
    html = html.replace('</head>', '<link rel="icon" href="data:,">\n</head>', 1)   # no /favicon.ico request
    html = re.sub(r'<table>', '<div class="table-wrap"><table>', html).replace('</table>', '</table></div>')
    open(HTML, 'w').write(html)
    print('wrote', MD, 'and', HTML, f'({len(html) / 1024:.0f} KB)')


if __name__ == '__main__':
    main()
