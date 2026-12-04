import picks from '../data/picks.json';
import ai from '../data/ai.json';
import podcast from '../data/podcast.json';
import community from '../data/videos.json';
import zh from '../data/zh.json';
import { rssResponse } from '../lib/rss.mjs';

export function GET() {
  return rssResponse('main', { picks, ai, podcast, community, zh });
}
