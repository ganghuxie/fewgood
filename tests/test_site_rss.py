import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://fewgood.io'
RSS_MODULE = './site/src/lib/rss.mjs'
ATOM = '{http://www.w3.org/2005/Atom}'


def node(script):
    return subprocess.check_output(
        ['node', '--input-type=module', '-e', script], cwd=ROOT, text=True
    )


@pytest.mark.parametrize('kind,title,path,description,count', [
    ('main', 'fewgood. 全站精选', '/',
     '少而精，只看值得花时间的好内容 · 每日 AI / 科技 / 视频播客与 HN 社区高赞精选', 12),
    ('community', 'fewgood. HN 社区推荐', '/community/',
     '来自 Hacker News 社区长期反复推荐的高赞长视频与经典演讲（按最新入选排序）', 30),
])
def test_rss_with_current_data(kind, title, path, description, count):
    xml = node(f'''
        import {{ generateRss }} from '{RSS_MODULE}';
        import {{ optionalFeed }} from './site/src/lib/feeds.mjs';
        console.log(generateRss('{kind}', {{
          picks: optionalFeed('picks'), ai: optionalFeed('ai'),
          podcast: optionalFeed('podcast'), community: optionalFeed('videos'),
          zh: optionalFeed('zh'),
        }}));
    ''')
    rss = ET.fromstring(xml)
    assert rss.tag == 'rss'
    assert rss.attrib == {'version': '2.0'}
    channel = rss.find('channel')
    assert channel.findtext('title') == title
    assert channel.findtext('link') == ORIGIN + path
    assert channel.findtext('description') == description
    assert channel.findtext('language') == 'zh-CN'
    assert channel.findtext('lastBuildDate').endswith(' GMT')
    assert channel.find(f'{ATOM}link').attrib == {
        'href': f'{ORIGIN}{path}rss.xml', 'rel': 'self', 'type': 'application/rss+xml',
    }
    items = channel.findall('item')
    assert len(items) == count
    links = [item.findtext('link') for item in items]
    assert len(set(links)) == count
    for item, link in zip(items, links):
        assert link.startswith(f'{ORIGIN}/v/') and link.endswith('/')
        guid = item.find('guid')
        assert guid.text == link
        assert guid.attrib == {'isPermaLink': 'true'}
        assert item.findtext('pubDate').endswith(' GMT')


def test_rss_duration_and_length_buckets():
    result = json.loads(node(f'''
        import {{ formatRssDuration, rssLengthLabel }} from '{RSS_MODULE}';
        const durations = [487, 914, 935, 953, 1199, 1200, 1224, 1752, 2411,
          3149, 3240, 3599, 3600, 3762, 4251, 11849];
        console.log(JSON.stringify(durations.map(s => [formatRssDuration(s), rssLengthLabel(s)])));
    '''))
    assert result == [
        ['8:07', '速看'], ['15:14', '速看'], ['15:35', '速看'], ['15:53', '速看'],
        ['19:59', '速看'], ['20:00', '深度'], ['20:24', '深度'], ['29:12', '深度'],
        ['40:11', '深度'], ['52:29', '深度'], ['54:00', '深度'], ['59:59', '深度'],
        ['1:00:00', '长谈'], ['1:02:42', '长谈'], ['1:10:51', '长谈'], ['3:17:29', '长谈'],
    ]


def test_rss_community_order_and_item_format():
    xml = node(f'''
        import {{ generateRss }} from '{RSS_MODULE}';
        const videos = Array.from({{ length: 33 }}, (_, i) => ({{
          id: String(i), selected_at: Math.floor(i / 2), last: 100 - i,
          title: 'Fallback', channel: 'A & B', duration_seconds: 953,
          published_at: '2026-11-30T04:26:55Z',
        }}));
        Object.assign(videos[32], {{ recommenders: 80, span_days: 2109 }});
        Object.assign(videos[30], {{ recommenders: 2, span_days: 3 }});
        const zh = {{ videos: {{
          32: {{ title_zh: '中文 "A" & <B>', blurb_zh: "甲 & <乙> '丙' " + '字'.repeat(40) }},
        }} }};
        console.log(generateRss('community', {{
          community: {{ videos, summary: {{ generated_at: 1796012815 }} }}, zh,
        }}));
    ''')
    assert '中文 &quot;A&quot; &amp; &lt;B&gt;' in xml
    assert '&amp; &lt;乙&gt; &apos;丙&apos;' in xml
    channel = ET.fromstring(xml).find('channel')
    assert channel.findtext('lastBuildDate') == 'Mon, 30 Nov 2026 04:26:55 GMT'
    items = channel.findall('item')
    expected_ids = [32] + [i for first in range(30, 0, -2) for i in (first, first + 1)]
    assert [item.findtext('link') for item in items] == [
        f'{ORIGIN}/v/{i}/' for i in expected_ids[:30]
    ]
    assert items[0].findtext('title') == '中文 "A" & <B>'
    assert items[0].findtext('pubDate') == 'Mon, 30 Nov 2026 04:26:55 GMT'
    assert items[0].findtext('description') == (
        "频道：A & B · 时长：15:53 · 速看 · HN 80 人推荐（跨 6 年）\n"
        "甲 & <乙> '丙' " + '字' * 28 + '…'
    )
    assert items[1].findtext('description').endswith('速看 · 跨 1 个月')
    assert items[2].findtext('description') == '频道：A & B · 时长：15:53 · 速看'
    assert items[2].findtext('title') == 'Fallback'


def test_main_rss_mix_skips_duplicates_and_fills_shortfall():
    xml = node(f'''
        import {{ generateRss }} from '{RSS_MODULE}';
        const feed = (...ids) => ({{ videos: ids.map((id, i) => ({{
          id, title: id, channel: id, duration_seconds: 1200,
          view_count: i, selected_at: i, last: i,
        }})) }});
        console.log(generateRss('main', {{
          picks: feed('p1', 'p2', 'p3', 'p4', 'p5', 'p6', 'p7', 'p8'),
          ai: feed('a1', 'a2', 'p1'), podcast: feed('p2', 'b1'),
          community: feed('c1', 'c2', 'a2'), zh: {{ videos: {{}} }},
        }}));
    ''')
    assert [item.text for item in ET.fromstring(xml).findall('channel/item/title')] == [
        'p1', 'p2', 'p3', 'p4', 'p5', 'p6', 'a2', 'a1', 'b1', 'c2', 'c1', 'p7',
    ]


def test_layout_advertises_both_rss_feeds():
    layout = (ROOT / 'site/src/components/Layout.astro').read_text()
    head = layout.split('<head>', 1)[1].split('</head>', 1)[0]
    assert 'const base = import.meta.env.BASE_URL' in layout
    assert '<link rel="alternate icon"' in head
    for title, path in [('fewgood. 全站精选', '/rss.xml'),
                        ('fewgood. HN 社区推荐', '/community/rss.xml')]:
        assert (f'<link rel="alternate" type="application/rss+xml" title="{title}" '
                f'href={{`${{base}}{path}`}}/>') in head
