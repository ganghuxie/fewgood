import { humanizeRecommendSpan } from './format.mjs';
import { sortVideos, videoUrl } from './pagination.mjs';

const origin = 'https://fewgood.io';
const channels = {
  main: {
    title: 'fewgood. 全站精选',
    path: '/',
    description: '少而精，只看值得花时间的好内容 · 每日 AI / 科技 / 视频播客与 HN 社区高赞精选',
  },
  community: {
    title: 'fewgood. HN 社区推荐',
    path: '/community/',
    description: '来自 Hacker News 社区长期反复推荐的高赞长视频与经典演讲（按最新入选排序）',
  },
};

const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' };
function escapeXml(value) {
  return String(value).replace(/[^\u0009\u000a\u000d\u0020-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/gu, '')
    .replace(/[&<>"']/g, char => entities[char]);
}

export function formatRssDuration(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  const remainder = String(seconds % 60).padStart(2, '0');
  return hours ? `${hours}:${String(minutes).padStart(2, '0')}:${remainder}` : `${minutes}:${remainder}`;
}

export function rssLengthLabel(seconds) {
  if (seconds < 20 * 60) return '速看';
  if (seconds < 60 * 60) return '深度';
  return '长谈';
}

function communityMeta(video) {
  const span = humanizeRecommendSpan(video.span_days);
  // The live feed showed span alone for two recommenders and omitted the
  // suffix when neither a span nor a larger recommendation count was available.
  if (video.recommenders < 3 || !video.recommenders) return span;
  const count = `HN ${video.recommenders} 人推荐`;
  return span ? `${count}（${span}）` : count;
}

function itemDescription(video, translation, channel) {
  const seconds = video.duration_seconds;
  const parts = [`频道：${video.channel}`, `时长：${formatRssDuration(seconds)}`, rssLengthLabel(seconds)];
  const suffix = channel === 'community' ? communityMeta(video) : '';
  if (suffix) parts.push(suffix);
  const blurb = [...(translation.blurb_zh?.trim() || '')];
  const excerpt = blurb.length > 40 ? `${blurb.slice(0, 40).join('')}…` : blurb.join('');
  return [parts.join(' · '), excerpt].filter(Boolean).join('\n');
}

function selectMainVideos(picks, ai, podcast, community) {
  // Take six homepage picks and two each from AI, podcast, and newest HN.
  // Keep site ordering within each source and fill any shortfall in source order.
  const sources = [
    [picks.videos, 6],
    [sortVideos(ai.videos, 'ai'), 2],
    [sortVideos(podcast.videos, 'podcast'), 2],
    [community, 2],
  ];
  const selected = new Map();
  function take(videos, limit) {
    for (const video of videos) {
      if (limit === 0 || selected.size === 12) break;
      if (selected.has(video.id)) continue;
      selected.set(video.id, video);
      limit -= 1;
    }
  }
  for (const [videos, quota] of sources) take(videos, quota);
  for (const [videos] of sources) take(videos, 12 - selected.size);
  return [...selected.values()];
}

function dateStamp(value) {
  return typeof value === 'number' ? value * 1000 : Date.parse(value);
}

export function generateRss(channel, { picks, ai, podcast, community, zh }) {
  const { title, path, description } = channels[channel];
  const newest = sortVideos(community.videos, 'community', 'newest');
  const videos = channel === 'community'
    ? newest.slice(0, 30)
    : selectMainVideos(picks, ai, podcast, newest);
  const sources = channel === 'community' ? [community, zh] : [picks, ai, podcast, community, zh];
  const timestamps = sources.map(feed => dateStamp(feed.generated_at ?? feed.summary?.generated_at));
  // Use the latest source refresh, with publication dates as a deterministic fallback.
  const sourceDates = timestamps.filter(Number.isFinite);
  const buildDate = new Date(Math.max(0, ...(sourceDates.length
    ? sourceDates
    : videos.map(video => dateStamp(video.published_at)).filter(Number.isFinite)))).toUTCString();

  const items = videos.map(video => {
    const translation = zh.videos[video.id] ?? {};
    const url = escapeXml(origin + videoUrl(channel, encodeURIComponent(video.id)));
    const published = dateStamp(video.published_at);
    return `    <item>
      <title>${escapeXml(translation.title_zh?.trim() || video.title)}</title>
      <link>${url}</link>
      <guid isPermaLink="true">${url}</guid>${Number.isFinite(published)
      ? `\n      <pubDate>${new Date(published).toUTCString()}</pubDate>` : ''}
      <description>${escapeXml(itemDescription(video, translation, channel))}</description>
    </item>`;
  });

  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>${escapeXml(title)}</title>
    <link>${origin}${path}</link>
    <description>${escapeXml(description)}</description>
    <language>zh-CN</language>
    <lastBuildDate>${buildDate}</lastBuildDate>
    <atom:link href="${origin}${path}rss.xml" rel="self" type="application/rss+xml" />
${items.join('\n')}
  </channel>
</rss>
`;
}

export function rssResponse(channel, feeds) {
  return new Response(generateRss(channel, feeds), {
    headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' },
  });
}
