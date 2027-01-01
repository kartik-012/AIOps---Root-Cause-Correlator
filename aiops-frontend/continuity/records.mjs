// Only committed exercise fixtures enter this bundle. Never export a database here.
export function fromFixture(f) {
  const id = 'CASE-' + String(f.scenario_id).padStart(3, '0')
  const source = f.injected_fault
  const rows = [source, ...f.cascade].sort((a,b) => a.t_offset - b.t_offset)
  const base = Date.UTC(2026,0,1,8,f.scenario_id)
  const stamp = seconds => new Date(base + 1000*seconds).toISOString()
  const names = new Map(f.services.map(s => [s.id,s.name]))
  const included = new Set(rows.map(r => r.service))
  const edges = f.dependencies.filter(e => included.has(e.from) && included.has(e.to))
  const incident = {
    id, timestamp_start:stamp(0), root_cause_service_id:source.service,
    root_cause_service_name:names.get(source.service),
    root_cause_type:f.name, confidence_at_detection:null,
    affected_services:[...included].map(service_id => ({service_id,service_name:names.get(service_id)})),
    anomalies:rows.map((r,i) => ({
      id:id+'-'+i,service_id:r.service,metric_type:r.metric,z_score:r.z_score,
      severity:r.severity,detected_at:stamp(r.t_offset)
    }))
  }
  return {
    incident, environment:'Synthetic drill', previous:[], team:null,
    assessment:{
      edges,
      checks:[
        {label:'First signal',state:'support',text:names.get(rows[0].service)+' reported '+rows[0].metric.replaceAll('_',' ')+' first.'},
        {label:'Scenario',state:'context',text:f.description+'.'},
        {label:'Call paths',state:edges.length?'support':'missing',text:edges.length?
          edges.map(e=>names.get(e.from)+' calls '+names.get(e.to)).join('. ')+'.':'No direct dependency is recorded for this pair.'},
        {label:'Change window',state:'missing',text:'No deployment history is attached to this exercise.'}
      ],
      alternative:'A shared dependency could explain the timing of these alerts.',
      test:'Compare traces from '+names.get(source.service)+' with caller traces in the same window before changing service settings.'
    }
  }
}
