const PLAN_STEPS = [
  { id: 'planner', label: 'Shaping your trip', match: /planner/i },
  { id: 'flight_agent', label: 'Finding flights', match: /flight/i },
  { id: 'hotel_agent', label: 'Picking stays', match: /hotel/i },
  { id: 'event_agent', label: 'Looking up events', match: /event/i },
  { id: 'aggregator', label: 'Bringing details together', match: /aggregator/i },
  { id: 'activity_extractor', label: 'Gathering activities', match: /activity/i },
  { id: 'geocoding_agent', label: 'Pinning places', match: /geocod/i },
  { id: 'scheduler', label: 'Building your days', match: /scheduler/i },
  { id: 'evaluator', label: 'Checking the plan', match: /evaluator/i },
  { id: 'map_generator', label: 'Drawing the map', match: /map/i },
  { id: 'report_formatter', label: 'Writing your itinerary', match: /report|formatter/i },
];

function resolveActiveIndex(agentStatus) {
  if (!agentStatus) return 0;
  const idx = PLAN_STEPS.findIndex((step) => step.match.test(agentStatus));
  return idx === -1 ? 0 : idx;
}

function PlanningTheater({ agentStatus, onCancel, error, onRetry, onEditBrief }) {
  const activeIndex = resolveActiveIndex(agentStatus);
  const liveLabel =
    PLAN_STEPS[activeIndex]?.label ||
    (agentStatus ? agentStatus.replace(/^Working on:\s*/i, '') : 'Getting started…');

  return (
    <section className="panel planning">
      <h2 className="planning-title">Building your trip</h2>
      <p className="planning-status" aria-live="polite">
        {error ? 'Something went wrong.' : liveLabel}
      </p>

      <ol className="timeline">
        {PLAN_STEPS.map((step, i) => {
          const state =
            error && i === activeIndex
              ? 'is-active'
              : i < activeIndex
                ? 'is-done'
                : i === activeIndex
                  ? 'is-active'
                  : '';
          return (
            <li key={step.id} className={`timeline-item ${state}`.trim()}>
              <span className="timeline-marker" aria-hidden="true" />
              <span>{step.label}</span>
            </li>
          );
        })}
      </ol>

      {error ? (
        <div className="planning-error" role="alert">
          <p>{error}</p>
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-primary" onClick={onRetry}>
              Try again
            </button>
            <button type="button" className="btn btn-ghost" onClick={onEditBrief}>
              Edit brief
            </button>
          </div>
        </div>
      ) : (
        <div className="planning-actions">
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancel
          </button>
        </div>
      )}
    </section>
  );
}

export default PlanningTheater;
export { PLAN_STEPS };
