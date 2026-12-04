import community from '../../data/videos.json';
import zh from '../../data/zh.json';
import { rssResponse } from '../../lib/rss.mjs';

export function GET() {
  return rssResponse('community', { community, zh });
}
