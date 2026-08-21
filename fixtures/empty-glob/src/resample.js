export const MAX_REDUCTION_PERCENT = 100;

/**
 * Samples retained after downsampling a buffer.
 *
 * reductionPercent is documented as 0..MAX_REDUCTION_PERCENT but is never
 * clamped, so a caller passing 150 gets a negative count back.
 */
export function retainedSamples(perChannel, channels, reductionPercent = 0) {
  const total = perChannel * channels;
  const dropped = Math.round((total * reductionPercent) / 100);
  return total - dropped;
}
