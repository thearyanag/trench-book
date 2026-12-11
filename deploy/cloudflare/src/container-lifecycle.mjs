// A Worker deployment does not replace an already-running raw container.
// Only rotate an outdated VM after its durable jobs have finished.
export async function reconcileContainerImage(container, port, versionId = '') {
  const desired = container.images.base;
  if (!desired) throw Error('Backend image is not configured');
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(desired));
  const label = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('').slice(0, 32);
  if (!container.running) return {label, replaced: false, deferred: false};

  const current = await container.inspect();
  // Runtime image references may keep the same alias across deployments.
  // A running VM must match the actual Worker version, not just that alias.
  const matches = versionId ? current?.labels?.['trenchbook-version'] === versionId
    : current?.image === desired || current?.labels?.['trenchbook-image'] === label;
  if (matches) {
    return {label, replaced: false, deferred: false};
  }
  const response = await container.getTcpPort(port).fetch('http://container/health', {
    signal: AbortSignal.timeout(2000),
  });
  if (!response.ok) throw Error('Cannot safely check the previous backend before upgrading');
  const health = await response.json();
  // Unknown or malformed job state is not permission to stop a VM.
  if (health.activeJobs !== false) return {label, replaced: false, deferred: true};
  await container.destroy();
  return {label, replaced: true, deferred: false};
}
