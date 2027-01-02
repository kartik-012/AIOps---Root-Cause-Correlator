// Only reviewed training revisions can supply steps. No shell or network action.
export const release = Object.freeze({
  id: 'RB-07',
  revision: '1.1',
  owner: 'Release engineering',
  scope: 'Candidate release · exercise only',
  title: 'Isolate the candidate',
  prerequisite:
    'Compare the same window, region and error definition on both cohorts. Stop if either baseline is missing.',
  rollback: 'Roll back if errors exceed 1% or p95 exceeds 350 ms.',
  steps: Object.freeze({
    ready: 'Check the release comparison before proposing a traffic change.',
    pending:
      'Ask a second responder to verify the baseline, change window and rollback thresholds.',
    approved:
      'Redirect the candidate cohort to the stable control in the simulation.',
    observed:
      'Compare both measures with the rollback limits before verifying.',
    verified: 'Keep monitoring and record the follow-up owner.',
    rejected: 'Record the objection and revisit the comparison.',
    reverted: 'Confirm the initial split is restored and reassess the cause.',
  }),
})
export function drafts(subject, phase, stage, version) {
  return {
    internal: `${subject} · ${phase || 'under investigation'} · simulation ${stage} · history v${version}`,
    external:
      phase === 'resolved'
        ? 'The service incident has been resolved. We are reviewing the outcome.'
        : phase === 'monitoring'
          ? 'We are monitoring recovery and will share verified changes.'
          : 'We are investigating a possible disruption. We will share verified impact as details become available.',
  }
}
