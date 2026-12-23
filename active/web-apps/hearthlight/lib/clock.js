export const SEASONS = {
  spring: {
    label: 'Spring',
    icon: '🌸',
    greetings: [
      'The window’s full of blossoms today.',
      'Spring! The paint water’s practically lemonade.',
    ],
  },
  summer: {
    label: 'Summer',
    icon: '☀️',
    greetings: [
      'The bees are busy, and so am I.',
      'Summer light makes every color a little louder.',
    ],
  },
  autumn: {
    label: 'Autumn',
    icon: '🍂',
    greetings: [
      'Smell that? Leaves and woodsmoke.',
      'The trees are spending their gold again. I approve.',
    ],
  },
  winter: {
    label: 'Winter',
    icon: '❄️',
    greetings: [
      'Mind the snow on the step—come warm up.',
      'Winter’s a good excuse for a second cup of tea.',
    ],
  },
};

export const PERIODS = {
  dawn: {
    label: 'dawn',
    theme: 'day',
    greetings: [
      'Early bird! The kettle’s just starting to sing.',
      'Look at that pink sky. I’m mixing a batch of it now.',
    ],
  },
  morning: {
    label: 'morning',
    theme: 'day',
    greetings: [
      'Morning! The light’s lovely on the garden.',
      'Fresh page, fresh tea. What shall we make?',
    ],
  },
  afternoon: {
    label: 'afternoon',
    theme: 'day',
    greetings: [
      'A slow afternoon—perfect for making something.',
      'The sun’s taking its time across the floor.',
    ],
  },
  dusk: {
    label: 'dusk',
    theme: 'night',
    greetings: [
      'Dusk already! I just lit the lamp.',
      'The sky’s doing its pink-and-purple trick. Quick, look.',
    ],
  },
  night: {
    label: 'night',
    theme: 'night',
    greetings: [
      'The stars are out. Stay as long as you like.',
      'Night’s the best time for a small, warm painting.',
    ],
  },
};

export function seasonForMonth(month) {
  if (month >= 2 && month <= 4) return 'spring';
  if (month >= 5 && month <= 7) return 'summer';
  if (month >= 8 && month <= 10) return 'autumn';
  return 'winter';
}

export function periodForHour(hour) {
  if (hour >= 5 && hour < 7) return 'dawn';
  if (hour >= 7 && hour < 12) return 'morning';
  if (hour >= 12 && hour < 17) return 'afternoon';
  if (hour >= 17 && hour < 20) return 'dusk';
  return 'night';
}

export function formatClockTime(date = new Date()) {
  const hours = date.getHours();
  const minutes = String(date.getMinutes()).padStart(2, '0');
  const hour12 = hours % 12 || 12;
  return `${hour12}:${minutes} ${hours >= 12 ? 'PM' : 'AM'}`;
}

export function getClockContext(date = new Date()) {
  const season = seasonForMonth(date.getMonth());
  const period = periodForHour(date.getHours());
  const seasonInfo = SEASONS[season];
  const periodInfo = PERIODS[period];
  const timeLabel = formatClockTime(date);
  return {
    season,
    seasonLabel: seasonInfo.label,
    seasonIcon: seasonInfo.icon,
    period,
    periodLabel: periodInfo.label,
    theme: periodInfo.theme,
    timeLabel,
    hour: date.getHours(),
    minute: date.getMinutes(),
    eyebrow: `${seasonInfo.label} ${periodInfo.label} · ${timeLabel} · kettle warm`,
  };
}

export function seasonalGreetings(context) {
  if (!context) return [];
  return [...PERIODS[context.period].greetings, ...SEASONS[context.season].greetings];
}
