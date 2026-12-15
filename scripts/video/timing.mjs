// A frame holds until the next presentation timestamp. Only send changing
// samples and the final three ticks needed for x264's two-frame reorder delay.
export function frameTiming(scenes) {
  let count = 0;
  const gaps = [];
  for (const [i, {chapter, samples}] of scenes.entries()) {
    if (!Number.isInteger(samples) || samples < 1 || samples > chapter.frames) {
      throw Error('Invalid animation sample count');
    }
    count += samples;
    const hold = chapter.frames - samples;
    const tail = i === scenes.length - 1 ? Math.min(3, hold) : 0;
    if (hold > tail) gaps.push('gte(N,' + count + ')*' + (hold - tail));
    if (i === scenes.length - 1) {
      return {tail, count: count + tail, pts: ['PTS', ...gaps].join('+')};
    }
  }
  throw Error('Empty film');
}
