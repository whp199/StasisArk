// What the wardrobe and the cabins can offer, written down for the server.
//   node web/art/things.mjs > web/art/things.json
import { FEAST_NAMES, HAIR_STYLES, HEADWEAR_NAMES } from './head.js';
import { BOTTOMS, CARRY, CLOTHS, HELD, NECK, SHOE_STYLES, TOPS } from './clothes.js';
import { COSTUMES } from './costumes.js';
import { CAPTAINS, CAST } from './cast.js';
import { TREASURES } from './treasures.js';
import { DEFAULT_ROOMS, PATTERNS, SLOTS, SLOT_KIND } from './cabin.js';

const about = t => Object.fromEntries(Object.entries(t).map(([k, v]) => [k, v.about]));
process.stdout.write(JSON.stringify({
  hair: HAIR_STYLES, headwear: HEADWEAR_NAMES, tops: about(TOPS), bottoms: BOTTOMS, neck: about(NECK), shoes: SHOE_STYLES, cloths: CLOTHS, held: Object.keys(HELD),
  hats: FEAST_NAMES, carry: CARRY, costumes: about(COSTUMES),
  treasures: Object.fromEntries(Object.entries(TREASURES).map(([k, t]) => [k, { where: t.where, about: t.about }])), patterns: PATTERNS, slots: SLOT_KIND, looks: CAST, captains: CAPTAINS, rooms: DEFAULT_ROOMS,
}, null, 1) + '\n');
