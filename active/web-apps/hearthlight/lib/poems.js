import { pick } from './core.js';

// Every stanza is complete and self-rhyming, so any combination reads cleanly.
// That keeps the generator from producing line-level nonsense while still
// giving repeated prompts plenty of room to feel new.
export const POEMS = {
  rain: {
    titles: ['Rain on the Roof', 'A Small Blue Weather', 'The Kettle Sings Back', 'Letters from the Clouds'],
    open: [
      [
        'The clouds pull their chairs up and settle right in,',
        'and tap on the roof like a patient old friend.',
        'The gutters start humming a low, muddy tune,',
        'and the garden drinks deep from a silver-spoon moon.',
      ],
      [
        'A soft gray curtain is drawn across town;',
        'the sky lets its little cold letters come down.',
        'Each window turns gold with a lamp lit inside,',
        'and the lane wears a puddle as wide as a tide.',
      ],
      [
        'The kettle begins its small, comforting lecture;',
        'the rain keeps the rhythm with practiced conjecture.',
        'The fire says, Sit down, and I’ll keep your feet warm—',
        'there’s nowhere to be in a soft gray-blue storm.',
      ],
    ],
    close: [
      [
        'The garden is writing in ink on the walk,',
        'and the roses lean close, pretending to talk.',
        'The screen door is beaded with small shining beads,',
        'and the whole thirsty world gets exactly what it needs.',
      ],
      [
        'A cup holds a small, steaming lake in its round,',
        'while the wind tests the latch with a tentative sound.',
        'The bread in the oven is singing off-key,',
        'and there’s nowhere on earth that I would rather be.',
      ],
      [
        'The gutters are gossiping, cheerful and quick;',
        'the candle is up to its small, steady trick.',
        'The cat has decided the rain is a bore',
        'and tucked in her paws till the sun’s at the door.',
      ],
      [
        'The lane is a mirror; the eaves are a drum;',
        'the window is steamy and the kettle is mum.',
        'The last of the light turns the puddles to brass,',
        'and the whole afternoon lets the quiet rain pass.',
      ],
    ],
    couplets: [
      ['So let the sky pour; we have nowhere to go—', 'the kettle is singing, and the lamp’s burning low.'],
      ['And if you should knock, wipe your boots at the door:', 'there’s a chair by the fire and a cup to pour.'],
      ['Stay till the last little cloud wanders by;', 'I’ve saved you the window, the blanket, and pie.'],
      ['Rain is the world’s oldest lullaby, soft and low—', 'it knows all the words, and it takes its time to go.'],
    ],
  },

  night: {
    titles: ['Firefly Night', 'A Pocket of Stars', 'The Moon Keeps Watch', 'Small Lanterns'],
    open: [
      [
        'The meadow tucks in under indigo skies,',
        'and the moon lifts one sleepy, silver-white eye.',
        'Little lamps of the evening, the fireflies arrive,',
        'like a thousand small thoughts that have just come alive.',
      ],
      [
        'The day folds its work up and sets it aside;',
        'the stars come out one at a time, satisfied.',
        'The crickets tune up in the tall, silver grass,',
        'and the moon pours a ribbon of light through the glass.',
      ],
      [
        'The pines make a hush, and the pond makes a shine,',
        'and the whole hill is breathing in three-quarter time.',
        'A little owl asks who is out in the blue,',
        'and the dark, like a blanket, says: only us two.',
      ],
    ],
    close: [
      [
        'Fireflies carry their lanterns of gold,',
        'and the dark is a story not yet fully told.',
        'Each flicker’s a note in a slow, drifting tune',
        'that the clover keeps humming beneath the white moon.',
      ],
      [
        'The window is warm with a square of soft light,',
        'and the kettle is humming goodnight, goodnight.',
        'The cat on the sill has one eye on the skies,',
        'watching small lanterns with half-open eyes.',
      ],
      [
        'A jar on the shelf is a little glass town',
        'where a handful of summer has settled down.',
        'They blink from their jar like a promise to keep',
        'while the house and the hillside lie quiet and deep.',
      ],
      [
        'A shooting star scribbles its name on the dark,',
        'and the pond keeps the copy beside the moon’s mark.',
        'The screen door is cool, and the grass is all dew,',
        'and the night feels like something that’s been waiting for you.',
      ],
    ],
    couplets: [
      ['So leave the porch light on, and leave the door wide;', 'the dark is a friend when you’ve someone inside.'],
      ['The stars are small lamps that somebody lit', 'so the long dark would feel like a good place to sit.'],
      ['Come sit in the dark where the fireflies play—', 'the evening has saved up a hundred things to say.'],
      ['The dark is enormous, and kind, and awake—', 'it saved you a star, and it saved you a lake.'],
    ],
  },

  garden: {
    titles: ['A Garden in July', 'Tomato Weather', 'The Bees Know First', 'Small Green Kingdom'],
    open: [
      [
        'The garden wakes early and puts on its green,',
        'the brightest and bossiest green ever seen.',
        'The beans climb their ladders, the peas ring the bell,',
        'and the whole sunny patch has a story to tell.',
      ],
      [
        'The tomatoes lean heavy and red on the vine,',
        'the pumpkins spread out like they own the whole line.',
        'The lettuce is frilly, the radishes bold,',
        'and the sun pours its honey down, thick and gold.',
      ],
      [
        'The daisies play checkers with bees on the lawn;',
        'the sprinkler goes ticking from dusk until dawn.',
        'The robin inspects every inch of the bed',
        'with a worm in his beak and a plan in his head.',
      ],
    ],
    close: [
      [
        'A handful of seeds is a promise, I’ve found;',
        'a little rain, a little sun, and it comes around.',
        'By August the fence is a riot of leaves,',
        'and the shed has tomatoes tucked under its eaves.',
      ],
      [
        'The bees are accountants of petal and sun;',
        'they tally the blossoms and never miss one.',
        'They hum a small song that is mostly a joke',
        'about how the pollen gets caught in your cloak.',
      ],
      [
        'The watering can has a tin-colored pour',
        'that makes the dry earth smell like something before.',
        'The sunflowers turn as the day drifts west',
        'to see who is tallest and who is the best.',
      ],
    ],
    couplets: [
      ['Take a tomato still warm from the sun—', 'there’s a whole summer’s worth in the eating of one.'],
      ['The garden is generous, row after row;', 'it asks for your hands and it gives back a glow.'],
      ['For every small seed that you tuck in the ground,', 'the summer pays back with a bright, buzzing sound.'],
      ['Leave a little room for the weeds by the wall;', 'the bees don’t mind, and they’ll visit them all.'],
    ],
  },

  snow: {
    titles: ['First Snow, No Hurry', 'The Quiet White', 'Footprints to the Door', 'A Soft White Letter'],
    open: [
      [
        'The sky turns to flannel, the wind tucks itself in,',
        'and the hillside lies still under silver-white skin.',
        'The first flakes come drifting, unhurried and small,',
        'like a whisper that’s settling over it all.',
      ],
      [
        'The garden puts on its best Sunday white;',
        'the fence posts wear sugar, the branches wear light.',
        'The lane disappears like a page freshly turned,',
        'and the pines stand like candles that haven’t quite burned.',
      ],
      [
        'The window fogs over; a small finger traces',
        'a heart and a house in the cold, misty places.',
        'The kettle is singing its slow winter hymn,',
        'while the roof wears white sugar right up to the brim.',
      ],
    ],
    close: [
      [
        'The robin puffs up like a small chestnut bun,',
        'and waits for the feeder to offer him one.',
        'The cat sits at the glass with a questioning blink',
        'and looks at the yard as if painted in ink.',
      ],
      [
        'We hang up our mittens, we shake out our coats;',
        'the snow keeps on writing its soft, silent notes.',
        'A sled at the door says, You know where I’ll be—',
        'down the white hill where the hill meets the sea.',
      ],
      [
        'At dusk all the windows glow warm as fresh bread,',
        'and the chimney writes smoke on the blue overhead.',
        'The snow keeps on falling, a slow, gentle thread',
        'that stitches the whole quiet world to its bed.',
      ],
    ],
    couplets: [
      ['Come in from the cold; leave your boots in the hall—', 'the fire’s burning bright, and there’s room for us all.'],
      ['The snow makes a silence so wide and so deep,', 'it tucks all the noisy old world in to sleep.'],
      ['So let it keep falling, no hurry, no sound;', 'there’s nowhere to be with white quiet around.'],
      ['Every flake is a small, wandering guest;', 'the hill sets a place at its long white table for the rest.'],
    ],
  },

  autumn: {
    titles: ['October, Generous', 'Cider and Gold', 'The Trees Turn Kind', 'A Warm Sleeve of Sky'],
    open: [
      [
        'The trees are spending their gold in the lane,',
        'and the wind keeps on counting it over again.',
        'The air smells of apples and woodsmoke and leaves,',
        'and the whole afternoon has rolled up its sleeves.',
      ],
      [
        'The maples are setting the hillside on fire;',
        'the pumpkins sit round like a small orange choir.',
        'The scarecrow keeps watch with his coat all askew,',
        'and the crows hold a meeting on what to do.',
      ],
      [
        'The lane is a rug made of rust-colored thread;',
        'the apples drop thumping like soft, heavy bread.',
        'The geese write their goodbyes in a long, scolding line,',
        'and the sun pours the last of its honey like wine.',
      ],
    ],
    close: [
      [
        'The cider is simmering, cinnamon-sweet;',
        'there’s wood in the basket and wool on our feet.',
        'The porch has a sweater of leaves on the floor,',
        'and the dog keeps on bringing the same stick for more.',
      ],
      [
        'The garden is done, but it’s proud of its mess;',
        'the vines have gone brown with a sleepy finesse.',
        'The last little pepper hangs on like a flame,',
        'as if it’s not ready to finish the game.',
      ],
      [
        'The sky puts its warm sleeve around the cold hill,',
        'the chimney is humming, the afternoon still.',
        'A jar of gold honey sits catching the light,',
        'and the season leans in for a long, cozy night.',
      ],
    ],
    couplets: [
      ['Take a deep breath of October’s bright air—', 'there’s cinnamon, apples, and smoke everywhere.'],
      ['The woods are undressing in amber and red;', 'the season is generous, and nothing’s unsaid.'],
      ['So rake up the leaves in a crisp, crackling pile', 'and jump in like a kid, if only for a while.'],
      ['The trees let their gold go and don’t call it loss—', 'they’re making a quilt for the first winter frost.'],
    ],
  },

  sea: {
    titles: ['Low Tide, High Spirits', 'A Small Blue Bay', 'Salt on the Windowsill', 'The Sea Sends Word'],
    open: [
      [
        'The tide steps back and the sand starts to shine',
        'with a shell like a button, a stone traced with lines.',
        'The gulls set out walking on careful, pink feet,',
        'while the sea folds its blue into rows, neat and sweet.',
      ],
      [
        'A boat with a sail the color of cream',
        'is drifting along like a thought in a dream.',
        'The lighthouse blinks slowly, one eye open wide,',
        'keeping watch over everything, harbor and tide.',
      ],
      [
        'The dock stretches out like a long wooden yawn,',
        'and the morning is stitching its gold on the lawn.',
        'A bucket is waiting with water and sand,',
        'for a castle with towers and flags on command.',
      ],
    ],
    close: [
      [
        'Salt on the windowsill, salt in the air,',
        'a little boat rocking without any care.',
        'The kettle is boiling for tea by the sea,',
        'and the waves keep on bringing their news back to me.',
      ],
      [
        'The tide pools hold cities of green and of gold,',
        'where a small crab is mayor, or so I am told.',
        'A hermit crab tries on a borrowed new shell,',
        'then hurries away with a story to tell.',
      ],
      [
        'At dusk the horizon turns peach and then rose;',
        'the fishing boats nod, and the wind starts to doze.',
        'A lantern comes on at the end of the pier,',
        'and the sea whispers low what we’re all glad to hear.',
      ],
    ],
    couplets: [
      ['Let the tide come and go, let it wander and roam—', 'there’s a chair on the porch, and it’s glad you came home.'],
      ['Pocket a shell, keep a little sea-sound;', 'there’s always a bit of the shore to be found.'],
      ['The ocean is old and it still likes to play;', 'it saves you a wave at the end of the day.'],
    ],
  },
};

export const SIGNATURES = [
  '— Pip, with paint on both paws',
  '— Pip, from the good chair by the fire',
  '— Pip, kettle on, door open',
  '— Pip, a little paint behind one ear',
];

export function generatePoem(scene, rng) {
  const source = POEMS[scene] ?? POEMS.garden;
  return {
    open: pick(rng, source.open),
    close: pick(rng, source.close),
    couplet: pick(rng, source.couplets),
    signature: pick(rng, SIGNATURES),
  };
}
