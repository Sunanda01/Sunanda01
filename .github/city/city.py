"""Rebuilds assets/city.svg ("sunanda.city") from live GitHub data.

Runs in GitHub Actions every day (see .github/workflows/city.yml). Standard library only.
Env: GH_TOKEN (a GitHub token), GH_LOGIN (username). For a local dry run without the API,
set CITY_FIXTURE to a JSON file shaped like the dict returned by collect().
"""
import json, os, sys, datetime as dt, urllib.request
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'assets', 'city.svg')
LOGIN = os.environ.get('GH_LOGIN', 'Sunanda01')

W, H = 880, 740
NAVY, BORDER, GOLD, CREAM, MUTED, SOFT, TEXT = '#0A1230', '#2A3766', '#E9C46A', '#FFF1C9', '#AEB8DA', '#C9D2F0', '#E8ECF8'
LEVEL = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}

# ------------------------------------------------------------------ data
def gql(query, variables):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f"bearer {os.environ['GH_TOKEN']}", 'Content-Type': 'application/json',
                 'User-Agent': 'sunanda-city'})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.load(r)
    if body.get('errors'):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body['data']

MAIN = '''query($login:String!){
  user(login:$login){
    createdAt
    pullRequests{ totalCount }
    repositories(ownerAffiliations:OWNER, privacy:PUBLIC, first:100, orderBy:{field:STARGAZERS, direction:DESC}){
      totalCount
      nodes{ stargazerCount }
    }
    contributionsCollection{
      totalCommitContributions
      contributionCalendar{
        totalContributions
        weeks{ contributionDays{ date weekday contributionCount contributionLevel } }
      }
    }
  }
}'''
YEAR = '''query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){
    contributionsCollection(from:$from, to:$to){
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
    }
  }
}'''

def collect():
    u = gql(MAIN, {'login': LOGIN})['user']
    cal = u['contributionsCollection']['contributionCalendar']
    weeks = [[(d['weekday'], LEVEL.get(d['contributionLevel'], 0), d['contributionCount']) for d in w['contributionDays']]
             for w in cal['weeks']]
    now = dt.datetime.now(dt.timezone.utc)
    first = int(u['createdAt'][:4])
    days = {}; all_time = 0; first_active = None
    for y in range(first, now.year + 1):
        to = min(dt.datetime(y, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc), now)
        c = gql(YEAR, {'login': LOGIN, 'from': f'{y}-01-01T00:00:00Z', 'to': to.strftime('%Y-%m-%dT%H:%M:%SZ')})
        yc = c['user']['contributionsCollection']['contributionCalendar']
        all_time += yc['totalContributions']
        if yc['totalContributions'] and first_active is None: first_active = y
        for w in yc['weeks']:
            for d in w['contributionDays']:
                days[d['date']] = d['contributionCount']
    return {
        'weeks': weeks,
        'last_year': cal['totalContributions'],
        'commits': u['contributionsCollection']['totalCommitContributions'],
        'all_time': all_time,
        'since': first_active or first,
        'longest': longest_streak(days),
        'repos': u['repositories']['totalCount'],
        'stars': sum(n['stargazerCount'] for n in u['repositories']['nodes']),
        'prs': u['pullRequests']['totalCount'],
        'updated': now.strftime('%d %b %Y'),
    }

def longest_streak(days):
    best = run = 0; prev = None
    for ds in sorted(days):
        d = dt.date.fromisoformat(ds)
        if days[ds] > 0:
            run = run + 1 if prev is not None and (d - prev).days == 1 and run else 1
            best = max(best, run)
        else:
            run = 0
        prev = d
    return best

# ------------------------------------------------------------------ drawing
FONTS = json.load(open(os.path.join(HERE, 'fonts.json')))

def text(x, y, s, font, size, fill, ls=0, anchor='start'):
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    l = f' letter-spacing="{ls:g}"' if ls else ''
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" fill="{fill}"{a}{l}>{escape(s)}</text>'

def stars(n, seed):
    import random
    rnd = random.Random(seed); out = []
    for _ in range(n):
        out.append(f'<circle class="tw" cx="{rnd.uniform(8, W-8):.1f}" cy="{rnd.uniform(6, H-6):.1f}" r="{rnd.choice([0.9,1.1,1.3,1.6])}" '
                   f'fill="{CREAM}" style="animation-delay:-{rnd.uniform(0,3):.2f}s"/>')
    return ''.join(out)

def render(s):
    f = lambda pts: ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
    n = len(s['weeks'])
    O = (12, 414); u = (11.4, -5.6); v = (6.6, 3.3)
    P2 = lambda c, r: (O[0] + c * u[0] + r * v[0], O[1] + c * u[1] + r * v[1])
    css = ''.join(f"@font-face{{font-family:'{k}';src:url(data:font/woff2;base64,{b}) format('woff2')}}" for k, b in FONTS.items())
    css += ('@keyframes tw{0%,100%{opacity:.25}50%{opacity:1}} .tw{animation:tw 3s ease-in-out infinite}'
            '@keyframes rise{from{transform:scaleY(0)}} .bd{transform-box:fill-box;transform-origin:50% 100%;animation:rise 1.4s ease-out both}'
            '@keyframes win{0%,100%{opacity:1}50%{opacity:.35}} .win{animation:win 4.5s ease-in-out infinite}'
            '@keyframes beam{from{transform:translateX(-160px)}to{transform:translateX(760px)}} .beam{animation:beam 16s ease-in-out infinite alternate}'
            '@keyframes sunspin{to{transform:rotate(360deg)}} .sunr{animation:sunspin 30s linear infinite}'
            '@keyframes glowp{0%,100%{transform:scale(1);opacity:.18}50%{transform:scale(1.25);opacity:.32}} .sung{animation:glowp 5s ease-in-out infinite}'
            '@media (prefers-reduced-motion: reduce){*{animation:none!important}}')
    CX, CY, CW, CH = 60, 138, 760, 580
    title = (f"sunanda.city — a skyline of her GitHub contributions: {s['last_year']:,} in the last year, {s['all_time']:,} all-time, "
             f"{s['longest']}-day longest streak, {s['commits']:,} commits, {s['repos']} repos")
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}">',
         f'<title>{escape(title)}</title><defs><style>{css}</style>',
         f'<clipPath id="card"><rect x="{CX}" y="{CY}" width="{CW}" height="{CH}" rx="22"/></clipPath>',
         '<linearGradient id="bm"><stop offset="0" stop-color="#E9C46A" stop-opacity="0"/><stop offset=".5" stop-color="#E9C46A" stop-opacity=".09"/>'
         '<stop offset="1" stop-color="#E9C46A" stop-opacity="0"/></linearGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="{NAVY}"/>', stars(40, 20),
         text(60, 92, 'Git stats', 'cg700', 36, TEXT), text(188.9, 92, '— sunanda.city, one tower per day', 'cg500i', 24, GOLD),
         text(60, 118, 'Built from her live contribution graph, refreshed every day: each lit tower is a day she shipped.', 'in400', 13, MUTED),
         f'<rect x="{CX}" y="{CY}" width="{CW}" height="{CH}" rx="22" fill="#0D1638" stroke="{BORDER}"/>',
         f'<g clip-path="url(#card)"><rect class="beam" x="{CX}" y="{CY}" width="140" height="{CH}" fill="url(#bm)"/></g>',
         f'<g transform="translate({CX+28} {CY+28})">']
    rays = ''.join(f'<line x1="0" y1="-19" x2="0" y2="-25" transform="rotate({a})"/>' for a in range(0, 360, 45))
    o.append(f'<g transform="translate(486 52)"><g class="sunr"><g stroke="{GOLD}" stroke-width="2" stroke-linecap="round">{rays}</g></g>'
             f'<circle class="sung" r="22" fill="{GOLD}" opacity=".18"/><circle r="13" fill="#F6D58A"/><circle r="13" fill="none" stroke="{CREAM}" stroke-width="1.2" opacity=".8"/></g>')
    ln = []
    for r in range(8):
        a, b = P2(0, r), P2(n, r); ln.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>')
    for c in range(n + 1):
        a, b = P2(c, 0), P2(c, 7); ln.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}"/>')
    o.append('<g stroke="#1F2D66" stroke-width=".7">' + ''.join(ln) + '</g>')
    tops = ['', '#3D52A8', '#5A70CF', '#8FA4EE', '#E9C46A']; bl = []
    for c, week in enumerate(s['weeks']):
        for (r, L, _cnt) in week:
            i = .06; h = L * 19 + 10 if L else 4 + ((c * 7 + r * 13) % 11)
            A, B, C, D = P2(c + i, r + i), P2(c + 1 - i, r + i), P2(c + 1 - i, r + 1 - i), P2(c + i, r + 1 - i)
            up = lambda q: (q[0], q[1] - h)
            ws = []
            if L:
                y = 7
                while y < h - 5:
                    for j, t in enumerate((.28, .62)):
                        x0 = D[0] + (C[0] - D[0]) * t; y0 = D[1] + (C[1] - D[1]) * t - y
                        dx = (C[0] - D[0]) * .18; dy = (C[1] - D[1]) * .18
                        if (c * 7 + r + y + j) % 3:
                            ws.append(f'<polygon class="win" points="{f([(x0,y0),(x0+dx,y0+dy),(x0+dx,y0+dy-3.6),(x0,y0-3.6)])}" fill="#FFD77A" '
                                      f'style="animation-delay:-{((c*13+r*7+y)%45)/10:.1f}s"/>')
                    y += 8
            rc, fc, tc = ('#16205A', '#22307A', tops[L]) if L else ('#131B4A', '#1A2558', '#25316C')
            bl.append((C[1], f'<g class="bd" style="animation-delay:{c*0.035:.2f}s"><polygon points="{f([B,C,up(C),up(B)])}" fill="{rc}"/>'
                             f'<polygon points="{f([D,C,up(C),up(D)])}" fill="{fc}"/><polygon points="{f([up(A),up(B),up(C),up(D)])}" fill="{tc}"/>'
                             + ''.join(ws) + '</g>'))
    bl.sort(key=lambda t: t[0]); o.extend(x for _, x in bl); o.append('</g>')
    tx, ty = CX + 28, CY + 28
    lit = sum(1 for w in s['weeks'] for (_, L, cnt) in w if cnt > 0)
    o += [text(tx, ty + 12, 'SUNANDA.CITY', 'in400', 12, '#9DB4FF', ls=3.6),
          text(CX + CW - 28, ty + 12, f"updated {s['updated']}", 'in400', 11, MUTED, anchor='end'),
          text(tx, ty + 78, f"{s['last_year']:,}", 'cg700', 72, CREAM),
          text(tx, ty + 104, 'contributions in the last year', 'jb400', 13, SOFT),
          text(tx, ty + 126, f"{lit} lit towers · {s['all_time']:,} all-time", 'jb400', 13, SOFT)]
    sy = ty + 458; colw = (704 - 36) / 4
    cols = [(f"{s['all_time']:,}", f"contributions since {s['since']}"), (str(s['longest']), 'longest streak (days)'),
            (f"{s['commits']:,}", 'commits last year'), (str(s['repos']), f"repos · {s['stars']} stars · {s['prs']} PRs")]
    for k, (num, lab) in enumerate(cols):
        x = tx + k * (colw + 12)
        o += [f'<line x1="{x:.1f}" y1="{sy}" x2="{x+colw:.1f}" y2="{sy}" stroke="{BORDER}"/>',
              text(x, sy + 42, num, 'cg700', 34, GOLD), text(x, sy + 62, lab, 'in400', 12, SOFT)]
    o.append('</svg>')
    return ''.join(o)

if __name__ == '__main__':
    fx = os.environ.get('CITY_FIXTURE')
    stats = json.load(open(fx)) if fx else collect()
    svg = render(stats)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w').write(svg)
    print(f"city.svg written: {stats['last_year']} last year, {stats['all_time']} all-time, streak {stats['longest']}, "
          f"{stats['commits']} commits, {stats['repos']} repos, {stats['stars']} stars, {stats['prs']} PRs")
