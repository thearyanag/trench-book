// Only the original saved job selects the account; operators cannot supply an owner.
export function recoveryCommand(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)
      || Object.keys(input).some(key => !['jobId','sourceId','apply'].includes(key))
      || !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(input.jobId || '')
      || !/^wrap-[a-f0-9]{32}$/.test(input.sourceId || '') || typeof input.apply !== 'boolean') {
    throw Error('Use an exact saved job, source snapshot, and apply flag');
  }
  return ['python3','-m','baglore','recover-wrap','--job',input.jobId,'--source',input.sourceId,
    ...(input.apply ? ['--apply'] : [])];
}
