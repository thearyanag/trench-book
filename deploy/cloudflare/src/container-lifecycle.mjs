// A Worker deployment does not replace an already-running raw container.
// Only rotate an outdated VM after its durable jobs have finished.
export const VERSION_LABEL = 'tb-version';
export function containerReleaseLabels(image) {
  return {'trenchbook-image':image.label,...(image.versionLabel?{[VERSION_LABEL]:image.versionLabel}:{})};
}

export async function reconcileContainerImage(container, port, versionId = '') {
  const desired = container.images.base;
  if (!desired) throw Error('Backend image is not configured');
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(desired));
  const label = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('').slice(0, 32);
  const versionDigest = versionId ? await crypto.subtle.digest('SHA-256',new TextEncoder().encode(versionId)) : null;
  const versionLabel = versionDigest ? Array.from(new Uint8Array(versionDigest),byte=>byte.toString(16).padStart(2,'0')).join('').slice(0,32) : '';
  if (!container.running) return {label, versionLabel, replaced: false, deferred: false};

  const current = await container.inspect();
  // Runtime image references may keep the same alias across deployments.
  // A deferred coordinator may start its old image with the new Worker's release header.
  // Match both fingerprints so a current version label cannot hide that stale image.
  const matches = versionId ? current?.labels?.[VERSION_LABEL] === versionLabel
      && current?.labels?.['trenchbook-image'] === label
    : current?.image === desired || current?.labels?.['trenchbook-image'] === label;
  if (matches) {
    return {label, versionLabel, replaced: false, deferred: false};
  }
  const response = await container.getTcpPort(port).fetch('http://container/health', {
    signal: AbortSignal.timeout(2000),
  });
  if (!response.ok) throw Error('Cannot safely check the previous backend before upgrading');
  const health = await response.json();
  // Unknown or malformed job state is not permission to stop a VM.
  if (health.activeJobs !== false) return {label, versionLabel, replaced: false, deferred: true};
  await container.destroy();
  return {label, versionLabel, replaced: true, deferred: false};
}
