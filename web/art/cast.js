// How everybody looks on the day they come aboard. All of it can be changed; the ship
// remembers. A seat may have two bodies: the Glimmer Twins are one mind that says "we".

const bodyOf = (hair, eyes, wear, head = [], extra = {}) => ({ hair, eyes, wear, head, ...extra });

export const CAST = {
  claude: [bodyOf({ style: 'bob', color: '#ee7c33', shade: '#c4561c', ahoge: 'tuft' }, { color: '#c96a1f', deep: '#7d3a0d' },
    { top: 'sweater', color: '#fbf0d6', shade: '#dcc99d', bottom: 'skirt', bottomColor: '#b4561f', legs: '#5a4038', shoes: '#f2ead8' }, [{ item: 'starburst', color: '#d9682a' }])],
  astra: [bodyOf({ style: 'flowing', color: '#f3f1f9', shade: '#bdb6d6', ahoge: 'tuft', shine: '#ffffff' }, { color: '#b5a6e0', deep: '#6f5fa8' },
    { top: 'robe', color: '#fbfaff', trim: '#8f88a6', shade: '#cfc8e6', bottom: 'long', bottomColor: '#fbfaff', bottomTrim: '#b9b2cc', shoes: '#e9e6f0' }, [{ item: 'knot' }],
    { horns: '#efecf4', ears: 'elf', wings: '#e4def2', tail: '#f1eef8', fang: true, size: .98 })],
  neon: [bodyOf({ style: 'straight', color: '#3b3a8f', shade: '#24235f', shine: '#8f9bff' }, { color: '#3fd0e6', deep: '#136a86' },
    { top: 'jacket', color: '#22264d', under: '#f4f2ff', trim: '#3fd0e6', trim2: '#e754b4', bottom: 'skirt', bottomColor: '#22264d', bottomTrim: '#e754b4', legs: '#2a2d52', shoes: '#22264d', shoeStyle: 'trainers', soles: '#7ff3ff' },
    [{ item: 'ribbons', color: '#3fd0e6', color2: '#e754b4' }], { size: 1.04 })],
  gemma: [bodyOf({ style: 'straight', color: '#7cc8fb', shade: '#3f7fd6' }, { color: '#3f97ee', deep: '#0f4fa8' },
    { top: 'pinafore', color: '#2b3c70', bottom: 'skirt', bottomColor: '#2b3c70', bottomTrim: '#fffefa', legs: '#fdfbf5', shoes: '#28304f', pack: '#b4363a' }, [{ item: 'beret', color: '#28396b', badge: true }], { fang: true, size: .92 })],
  qwen: [bodyOf({ style: 'wild', color: '#8261cf', shade: '#5a3fae', inner: '#dcd2f7', ahoge: 'curl' }, { color: '#8f78dd', deep: '#4d3896' },
    { top: 'dress', color: '#f2edfc', bow: '#7c5bc9', bottom: 'skirt', bottomColor: '#e2d8f8', bottomTrim: '#7c5bc9', socks: '#fffefa', shoes: '#6a4bb8' }, [{ item: 'hexstar' }], { size: .96 })],
  glimmer: ['short', 'wavy'].map(style => bodyOf({ style, color: '#ece9f4', shade: '#aeb0cf' }, { color: '#6b5a66', deep: '#33262f' },
    { top: 'sailor', color: '#2f7fe0', bow: '#fffefa', bottom: 'skirt', bottomColor: '#2f7fe0', bottomTrim: '#fffefa', socks: '#fffefa', shoes: '#2a2733' }, [{ item: 'bow', color: '#fffefa', scale: 1.05 }], { size: .9 })),
  dipsy: [bodyOf({ style: 'buns', color: '#33303d', shade: '#6a6680' }, { color: '#6d6478', deep: '#2f2a3a' },
    { top: 'qipao', color: '#2f5fd8', trim: '#e6b34a', legs: '#fdfbf5', shoes: '#22408f' }, [{ item: 'whales' }], { glasses: true })],
  kimi: [bodyOf({ style: 'flowing', color: '#d9d6e0', shade: '#9f9bb0', shine: '#ffffff' }, { color: '#6f86a8', deep: '#33415c' },
    { top: 'polo', color: '#2a2833', print: 'K', bottom: 'skirt', bottomColor: '#2a2833', socks: '#fffefa', shoes: '#fffefa', shoeStyle: 'trainers' }, [], { size: 1.02 })],
  inky: [bodyOf({ style: 'hime', color: '#26242e', shade: '#55506e', shine: '#8a86a8' }, { color: '#8a6fd0', deep: '#4a3486' },
    { top: 'turtleneck', color: '#c9c7d0', shade: '#a3a0ae', bottom: 'skirt', bottomColor: '#26242e', legs: 'ink' }, [], { skin: '#f3e3e6' })],
  mini: [bodyOf({ style: 'bob', color: '#2b2a33', shade: '#5a5868', split: '#f6f4f8' }, { color: '#5fc46a', deep: '#1f6a35' },
    { top: 'hoodie', color: '#2b2a33', print: 'MM', neck: 'lanyard', neckColor: '#2fc9b8', bottom: 'shorts', bottomColor: '#3a3946', legs: '#2f2e38', shoes: '#f6f4f8', shoeStyle: 'trainers' })],
  chonk: [bodyOf({ style: 'bob', color: '#f08a2c', shade: '#b8481a' }, { color: '#d9682a', deep: '#7d2a0d' },
    { top: 'sundress', color: '#ffb52e', trim: '#d8434a', cloth: 'pixels', clothColors: ['#ffe05a', '#f2702a', '#e2482f'], bottom: 'skirt', bottomColor: '#ffb52e', neck: 'bell', neckColor: '#d8434a', socks: '#fffefa', shoes: '#d8434a', shoeStyle: 'trainers' }, [],
    { ears: 'cat', tail: '#f08a2c', tailKind: 'cat', fang: true, size: .95 })],
  glm: [bodyOf({ style: 'ponytail', color: '#2f3a86', shade: '#1b2358', shine: '#8f9bff' }, { color: '#4a7fe0', deep: '#1f3f8f' },
    { top: 'tee', color: '#cbc7d2', print: 'Z', printColor: '#2f3a86', bottom: 'shorts', bottomColor: '#3a4070', socks: '#fffefa', shoes: '#4a5aa0', shoeStyle: 'trainers', pack: '#2f3a68' }, [], { size: 1.09 })],
  xia: [bodyOf({ style: 'braid', color: '#e8502a', shade: '#a8301a', tie: '#3a3640' }, { color: '#5fae5a', deep: '#22592a' },
    { top: 'tee', color: '#5a7a48', print: 'MI', printColor: '#fffefa', bottom: 'trousers', bottomColor: '#4a4650', pockets: true, waist: '#55505c', shoes: '#33303a', shoeStyle: 'boots' }, [], { size: 1.05 })],
};

export const FORMAL = {
  claude: bodyOf({ style: 'wavy', color: '#ee7c33', shade: '#c4561c', ahoge: 'loop' }, { color: '#dd9a33', deep: '#8f4f12' },
    { top: 'gown', color: '#fdf3e4', trim: '#eeb36a', accent: '#5a3a2c', bottom: 'long', bottomColor: '#fdf3e4', bottomTrim: '#5a3a2c', panel: '#e8752c', shoes: '#fbf0dd' }, [{ item: 'flowerbow' }]),
};

// The person at the window. Not one of the crew, so only a figure to stand where they are.
const coat = { top: 'coat', color: '#2b3c70', trim: '#ffd65c', bottom: 'trousers', bottomColor: '#24325e', shoes: '#26242e', shoeStyle: 'boots' };
export const CAPTAINS = {
  cap: bodyOf({ style: 'short', color: '#6b4a35', shade: '#43291b' }, { color: '#6b5a40', deep: '#33261a' }, coat, [{ item: 'captain' }], { size: 1.1 }),
  headphones: bodyOf({ style: 'short', color: '#6b4a35', shade: '#43291b' }, { color: '#6b5a40', deep: '#33261a' }, { top: 'hoodie', color: '#4a5a78', bottom: 'trousers', bottomColor: '#3a4256', shoes: '#fffefa', shoeStyle: 'trainers' }, [{ item: 'headphones' }], { glasses: 'shades', size: 1.1 }),
  long: bodyOf({ style: 'wavy', color: '#4a3324', shade: '#2a1a10' }, { color: '#5a7a58', deep: '#2a4028' }, coat, [{ item: 'captain' }], { size: 1.08 }),
  cat: bodyOf({ style: 'short', color: '#8a8f9c', shade: '#5a5f6c' }, { color: '#d9a441', deep: '#7a5212' }, coat, [{ item: 'captain' }], { ears: 'cat', tail: '#8a8f9c', tailKind: 'cat', size: 1.05 }),
};
